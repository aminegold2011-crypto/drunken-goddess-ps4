import pathlib
import re
from collections import Counter

def toks(p):
    t = pathlib.Path(p).read_text(encoding="utf-8", errors="replace")
    strs = set(re.findall(r'"([^"\n]{2,90})"', t))
    nums = re.findall(r'(?<![\w.])-?\d+(?:\.\d+)?f?', t)
    nums = [float(x.rstrip('f')) for x in nums if re.fullmatch(r'-?\d+(\.\d+)?f?', x)]
    return strs, nums, t

o = pathlib.Path(r"C:\taming\owner_ov_tmp\taming\overrides\Assets\Scripts\Assembly-CSharp\LockerMiniGame\LockerCutscene.cs")
r = pathlib.Path(r"C:\taming\raw_18248389564\x\Assets\Scripts\Assembly-CSharp\LockerMiniGame\LockerCutscene.cs")
os_, on, ot = toks(o)
rs, rn, rt = toks(r)
print("owner-only strings:", sorted(x for x in os_ - rs if not x.startswith("Tooltip"))[:60])
print("raw-only strings:", sorted(x for x in rs - os_ if len(x) < 70)[:80])
print("owner-only nums:", sorted(set(on) - set(rn)))
print("raw-only nums:", sorted(set(rn) - set(on))[:100])
print("owner nums counts:", sorted(Counter(on).items())[:80])
# method names in raw vs owner
def methods(t):
    return set(re.findall(r'\b(?:private|public|protected|internal|static|unsafe|virtual|override|sealed|async|\s)+[\w<>\[\],.?]+\s+(\w+)\s*\(', t))
om = methods(ot); rm = methods(rt)
print("owner methods not in raw:", sorted(x for x in om - rm if not x.startswith('_003C'))[:40])
print("raw methods not in owner:", sorted(x for x in rm - om if not x.startswith('_003C'))[:40])
