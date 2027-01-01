import re,sys
p=r"C:\taming\il\DanaController.il.txt"
lines=open(p,encoding="utf-8",errors="replace").read().splitlines()
cur=None
for i,l in enumerate(lines,1):
    m=re.match(r"\s*\.method\s+(.*)",l)
    if m:
        # collect signature lines until '{'
        sig=[]
        j=i-1
        while j<len(lines) and "{" not in lines[j]:
            sig.append(lines[j].strip()); j+=1
        s=" ".join(sig)
        mm=re.search(r"([\w'<>`]+)\s*\(", s)
        nm=re.search(r"(::[^\s(]+)\s*\(", s)
        print(f"{i:5d} {nm.group(1) if nm else s[:90]}")
