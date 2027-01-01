import json, subprocess
repo=r"C:\dgps4-a28\repo"
def raw(ref,path):
    return subprocess.run(["git","-C",repo,"show",f"{ref}:{path}"],capture_output=True,check=True).stdout
def load(ref,path="analysis/gameplay/p16_agent5_extra_vectors.json"):
    rawb=raw(ref,path); d=json.loads(rawb)
    vs=d["vectors"] if isinstance(d,dict) else d
    return {v["id"]: v for v in vs}
b=load("fa616d3c"); a60=load("origin/agent-60/help-fix03"); a55=load("origin/agent-55/help-fix03")
changed=[k for k in b if b[k]!=a60[k]]
print("extra vectors: base",len(b),"a60",len(a60),"changed",len(changed),"a55==a60:", a55==a60)
cats={}
for k in changed:
    ob, nb = b[k].get("expected"), a60[k].get("expected")
    keys=[]
    if ob.get("events")!=nb.get("events"): keys.append("events")
    if ob.get("state")!=nb.get("state"):
        add=set(nb.get("state",{}))-set(ob.get("state",{}))
        dif=[x for x in ob.get("state",{}) if x in nb.get("state",{}) and ob["state"][x]!=nb["state"][x]]
        keys.append("state(+%s,-%s)" % (",".join(sorted(add)), ",".join(dif)))
    for q in ("return","result"):
        if ob.get(q)!=nb.get(q): keys.append(q)
    t="+".join(keys); cats.setdefault(t,[]).append(k)
for t, ks in sorted(cats.items(), key=lambda kv:-len(kv[1])):
    print(f"  {len(ks):2d}  {t}: {', '.join(ks[:8])}{' ...' if len(ks)>8 else ''}")
