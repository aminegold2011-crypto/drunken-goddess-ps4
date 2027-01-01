import json, os, re, subprocess, hashlib
WT = r"C:\dgps4-a45\work\wt_par04_a45"
files = [
 "analysis/gameplay/p87_fam_level_conformance.json",
 "analysis/gameplay/p87_agent43_level_state_vectors.json",
 "analysis/gameplay/p87_agent57_level_cost_native.json",
 "analysis/gameplay/p87_agent1_state_contract_evidence.json",
 "analysis/gameplay/p87_agent39_level_cost_native.json",
 "analysis/gameplay/p87_agent11_level_cost_disasm.json",
]
for rel in files:
    p = os.path.join(WT, rel)
    data = json.load(open(p, encoding="utf-8"))
    print("\n==", rel, "top keys:", list(data.keys()))
    for key in ("source", "provenance", "source_files", "inputs", "pins", "baseline_commit", "generated_from"):
        if key in data:
            s = json.dumps(data[key], indent=1, sort_keys=True)
            print(f"--- {key} ({len(s)} chars) ---")
            print(s[:2200])
            if len(s) > 2200: print("... [truncated]")
