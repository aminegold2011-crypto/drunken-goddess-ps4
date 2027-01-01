import subprocess, hashlib, json, os
repo=r"C:\dgps4-a5\repo"
def blob(ref,path):
    return subprocess.check_output(["git","-C",repo,"show",f"{ref}:{path}"])
for ref in ["a520f1f1","4bf6eace","35e15dee","d8d0a25f"]:
    try:
        b=blob(ref,"docs/ps4/release_signoff.md")
        print("signoff",ref,len(b),hashlib.sha256(b).hexdigest())
    except Exception as e:
        print("signoff",ref,"ERR",str(e)[:80])
for ref in ["a520f1f1","origin/main","35e15dee"]:
    for p in ["RELEASE_NOTES.md","docs/RELEASE_NOTES.md"]:
        try:
            b=blob(ref,p); print("notes",ref,p,len(b),hashlib.sha256(b).hexdigest())
        except Exception: print("notes",ref,p,"MISSING")
# components blocker count/status
c=json.loads(blob("a520f1f1","analysis/release_gate/final/components.json"))
comps={x["id"]:x["status"] for x in c["components"]}
bl=sum(len(x.get("blockers",[])) for x in c["components"])
print("components", json.dumps({"tree_label":c.get("tree_label"),"generated":c.get("generated_utc"),"statuses":comps,"blocker_count":bl}, separators=(",",":")))
# final_verdict stale summary
fv=json.loads(blob("a520f1f1","analysis/release_gate/final_verdict.json"))
print("final_verdict", json.dumps({"generated":fv.get("generated_utc"),"tree":fv.get("tree"),"verdict_status":fv["verdict"]["status"],"exit":fv["verdict"]["exit_code"],"blockers":len(fv["verdict"].get("blockers",[])),"components":{x["id"]:x["status"] for x in fv["components"]}}, separators=(",",":"))[:800])
tg=json.loads(blob("a520f1f1","analysis/release_gate/final/truth_gate.json"))
print("truth_gate", tg["generated_utc"], tg["tree"], tg["inputs"]["signoff_sha256"], tg["verdict"]["status"], tg["verdict"]["exit_code"])
# original token scan
orig=r"C:\dgps4-cache\original"
targets=[]
for dp,dn,fn in os.walk(orig):
    for f in fn:
        if f.lower().endswith((".ucas",".utoc",".pak",".exe")):
            p=os.path.join(dp,f)
            targets.append((p,os.path.getsize(p)))
print("ORIG targets:", [(os.path.relpath(p,orig).replace("\\","/"),s) for p,s in targets])
tokens=[b"Boot.umap",b"BP_GameMode_Boot",b"WB_Boot",b"WB_LanguageSelect",b"WB_Title",b"CS_Title_NewGame",b"BCS_BootFlowSubsystem",b"BCS_SystemSaveGame",b"HasPlayedBootFlow",b"SaveGames/",b"T_PRERENDER_OP_EN"]
for p,s in targets:
    if not p.lower().endswith((".ucas",".utoc")): continue
    data=open(p,"rb").read()
    print("SCAN", os.path.basename(p), len(data))
    for t in tokens:
        c=data.count(t)
        off=data.find(t)
        print("  ", t.decode(), c, ("0x%x"%off if off>=0 else ""))
# exe strings token scan without loading 151MB fully? load fine
for p,s in targets:
    if p.lower().endswith(".exe") and "PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe" in p:
        data=open(p,"rb").read()
        print("SCAN EXE", len(data), hashlib.sha256(data).hexdigest())
        for t in [b"HasPlayedBootFlow", b"ShouldPlayBootFlow", b"NeedsFirstLanguageSelect", b"SaveGames/", b"-NoEOS", b"-language", b"T_PRERENDER_OP_EN"]:
            c=data.count(t); off=data.find(t)
            print("  ", t.decode(), c, ("0x%x"%(off) if off>=0 else ""))
