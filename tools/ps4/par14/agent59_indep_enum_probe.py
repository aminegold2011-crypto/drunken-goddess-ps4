"""Independent PE static UEnum decode for EBCS_FamSkillWeightScaling (agent-59 P14-D).
Pure-stdlib struct parse of the original shipping exe; does not reuse agent-56's probe code.
Verifies exe size/sha256, maps VA 0x1478ea2c8 -> file offset via PE section table, reads
3 x {uint64 name_ptr, int64 value} records and the NUL-terminated names.
"""
import hashlib, json, struct, sys

EXE = r"C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe"
EXP_SIZE = 151393064
EXP_SHA = "9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082"
ENUM_VA = 0x1478EA2C8
COUNT = 3

def main():
    data = open(EXE, "rb").read()
    sha = hashlib.sha256(data).hexdigest()
    assert len(data) == EXP_SIZE, (len(data), EXP_SIZE)
    assert sha == EXP_SHA, sha
    assert data[:2] == b"MZ"
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    assert data[pe:pe+4] == b"PE\0\0"
    coff = pe + 4
    nsec = struct.unpack_from("<H", data, coff + 2)[0]
    opt_size = struct.unpack_from("<H", data, coff + 16)[0]
    opt = coff + 20
    magic = struct.unpack_from("<H", data, opt)[0]
    assert magic == 0x20B, hex(magic)
    image_base = struct.unpack_from("<Q", data, opt + 24)[0]
    sec = opt + opt_size
    secs = []
    for i in range(nsec):
        off = sec + i * 40
        name = data[off:off+8].rstrip(b"\0").decode(errors="replace")
        vsize, vaddr, rsize, rptr = struct.unpack_from("<IIII", data, off + 8)
        secs.append((name, vaddr, max(vsize, rsize), rsize, rptr))

    def va_to_off(va):
        rva = va - image_base
        for name, vaddr, span, rsize, rptr in secs:
            if vaddr <= rva < vaddr + span and (rva - vaddr) < rsize:
                return rptr + (rva - vaddr), name
        raise ValueError(f"VA {va:#x} not in any section")

    def read_cstr(va):
        off, _ = va_to_off(va)
        end = data.index(b"\0", off)
        return data[off:end].decode("utf-8")

    out = {"exe_sha256": sha, "exe_size": len(data), "image_base": hex(image_base), "enum_va": hex(ENUM_VA), "entries": []}
    for i in range(COUNT):
        voff, secname = va_to_off(ENUM_VA + i * 16)
        name_ptr, value = struct.unpack_from("<Qq", data, voff)
        full = read_cstr(name_ptr)
        out["entries"].append({"index": i, "record_va": hex(ENUM_VA + i * 16), "record_file_off": hex(voff),
                               "section": secname, "name_ptr": hex(name_ptr), "value": value, "name": full})
        print(f"[{i}] VA {ENUM_VA + i*16:#x} file {voff:#x} ({secname}) value={value} name={full}")
    json.dump(out, open(sys.argv[1], "w"), indent=2)
    print("wrote", sys.argv[1])

if __name__ == "__main__":
    main()
