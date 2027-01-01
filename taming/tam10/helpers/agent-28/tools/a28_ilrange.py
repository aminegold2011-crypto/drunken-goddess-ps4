import sys,re
p=r"C:\taming\il\DanaController.il.txt"
lines=open(p,encoding="utf-8",errors="replace").read().splitlines()
a,b=int(sys.argv[1]),int(sys.argv[2])
for i in range(a-1,min(b,len(lines))):
    t=lines[i].rstrip()
    s=t.strip()
    if not s: continue
    if s.startswith("//"): continue
    if s.startswith(".locals") or s.startswith("[") or s.startswith(")") or s.startswith(".maxstack"): continue
    if s.startswith(".method") or s.startswith("instance ") or s.startswith("void ") or s.startswith("bool ") or s.startswith("string ") or s.startswith("class ") or s.startswith("valuetype ") or s.startswith("float32 ") or s.startswith("int32 ") or s.startswith("object ") or s.startswith(") cil managed") or s.startswith("} // end") or s.startswith("{") or s.startswith("}"):
        if s.startswith(".method") or s.startswith("} // end"): print(f"{i+1}: {s}")
        continue
    print(f"{i+1}: {s}")
