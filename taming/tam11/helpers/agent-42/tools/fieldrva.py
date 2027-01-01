import hashlib
import struct
import subprocess

path = r"C:\taming\dll\Assembly-CSharp.dll"
raw = open(path, "rb").read()

# --- extract field RVA via dnfile (iterate Field rows directly)
import dnfile

pe = dnfile.dnPE(path)
field_rvas = {}
for row in pe.net.mdtables.FieldRva.rows:
    try:
        fidx = row.Field.row_index
        field_rvas[fidx] = row.Rva
    except Exception as e:
        print("fldrva err", e)

print("FieldRVA rows:", len(field_rvas))
WANT = "AEDCACA1F62BCF80BBFC103827233B2CBE90D37598BF71B78F953BBC342C2F69"
for i, fld in enumerate(pe.net.mdtables.Field.rows, 1):
    fn = str(fld.Name)
    if "AEDCACA" in fn:
        rva = field_rvas.get(i)
        print("Field row", i, fn, "RVA", hex(rva) if rva else None)
        if rva:
            for s in pe.sections:
                if s.VirtualAddress <= rva < s.VirtualAddress + s.Misc_VirtualSize:
                    off = s.PointerToRawData + (rva - s.VirtualAddress)
                    data = raw[off:off + 28]
                    print("file off", hex(off), "bytes", data.hex())
                    print("floats LE:", list(struct.unpack("<7f", data)))
                    break

# verify extracted owner_ov_tmp files against bcb6b6e8 blobs
import pathlib

base = pathlib.Path(r"C:\taming\owner_ov_tmp\taming\overrides\Assets\Scripts\Assembly-CSharp")
for p in base.rglob("*.cs"):
    rel = p.relative_to(base).as_posix()
    blob = subprocess.check_output(
        ["git", "-C", r"C:\dgps4-a42\repo", "show", f"origin/agent-18/tam11:taming/overrides/Assets/Scripts/Assembly-CSharp/{rel}"]
    )
    same = hashlib.sha256(blob).hexdigest() == hashlib.sha256(p.read_bytes()).hexdigest()
    print(rel, len(p.read_bytes()), "match_origin=", same)
