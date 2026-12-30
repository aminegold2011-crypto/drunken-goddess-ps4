import sys, subprocess
from pathlib import Path
sys.path.insert(0, r"C:\taming-work\tools")
import compile as comp

src = Path(r"C:\taming-work\apicheck\src")
out = Path(r"C:\taming-work\apicheck\agent26-subset.dll")
refs = comp.build_refs()
args = ["dotnet", comp.CSC, "-nologo", "-noconfig", "-nostdlib+", "-target:library", "-langversion:9.0", "-unsafe+", "-deterministic+",
        "-nowarn:CS0162,CS0168,CS0219,CS0414,CS0649,CS0108,CS0114,CS0618,CS1998,CS0169,CS0067",
        f"-out:{out}"]
for r in refs:
    args.append(f"-r:{r}")
for f in sorted(src.glob("*.cs")):
    args.append(str(f))
p = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
print("rc", p.returncode)
print(p.stdout)
print(p.stderr)
