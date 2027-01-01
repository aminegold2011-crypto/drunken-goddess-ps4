import os
import subprocess
import sys

GXX = r"C:\mingw64\bin\g++.exe"
PROBE = r"C:\dgps4-a22\work\par03\probe_progress_xp.cpp"
LIBS_ORDER = [
    "dg_gameplay_session",
    "dg_gameplay_data",
    "dg_bar_rules",
    "dg_scoring",
    "dg_gameplay_data",
    "dg_fam_runtime",
    "dg_avsync",
    "dg_core_state",
    "dg_render",
    "dg_video",
    "dg_platform",
    "dg_audio",
    "dg_text",
]


def build(inc, libdir, out, defines=()):
    cmd = [GXX, "-std=c++20", "-O2", "-I", inc]
    cmd += [f"-D{d}" for d in defines]
    cmd += [PROBE, "-o", out]
    for name in LIBS_ORDER:
        cmd.append(os.path.join(libdir, f"lib{name}.a"))
    cmd += ["-lwinmm", "-luser32", "-lkernel32", "-lgdi32", "-lwinspool",
            "-lshell32", "-lole32", "-loleaut32", "-luuid", "-lcomdlg32", "-ladvapi32"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    print(f"build {out}: rc={r.returncode}")
    if r.returncode != 0:
        print(r.stderr[-3000:])
    return r.returncode == 0


def run(exe, log):
    r = subprocess.run([exe], capture_output=True, text=True)
    print(f"run {exe}: rc={r.returncode}")
    print(r.stdout, end="")
    if r.stderr:
        print("stderr:", r.stderr[-1000:])
    with open(log, "w", encoding="utf-8") as f:
        f.write(r.stdout)
    return r.returncode == 0


base = r"C:\dgps4-a22\work\par03"
if "--baseline" in sys.argv:
    ok = build(r"C:\dgps4-a22\work\p95\wt_clean\src",
               r"C:\dgps4-a22\work\p95\host_build\lib",
               os.path.join(base, "probe_baseline.exe"))
    if ok:
        run(os.path.join(base, "probe_baseline.exe"), os.path.join(base, "probe_baseline.txt"))
if "--fixed" in sys.argv:
    ok = build(r"C:\dgps4-a22\repo\src",
               r"C:\dgps4-a22\work\par03\build\lib",
               os.path.join(base, "probe_fixed.exe"), defines=("DG_FIXED_PROBE",))
    if ok:
        run(os.path.join(base, "probe_fixed.exe"), os.path.join(base, "probe_fixed.txt"))
