#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verify and disassemble the native function anchors of the p40 bar state machine dossier.

Usage:
  python tools/rev/disasm_bar_native_anchors.py \
      --exe "C:\\dgps4-cache\\original\\...\\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe" \
      [--dossier analysis/rev/bar_state_machine_functions.json] [--insns 12]

Requires: pefile, capstone (pip install pefile capstone). Prints each anchor's VA, verified
prefix32 sha256 and first N disassembled instructions; exits nonzero on any mismatch.
"""
import argparse
import hashlib
import json
import os
import sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--exe', required=True)
    ap.add_argument('--dossier', default=os.path.join(
        os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
        'analysis', 'rev', 'bar_state_machine_functions.json'))
    ap.add_argument('--insns', type=int, default=12)
    args = ap.parse_args()
    import pefile
    import capstone

    dossier = json.load(open(args.dossier, encoding='utf-8'))
    prov = dossier.get('provenance', {}).get('shipping_exe', {})
    data = open(args.exe, 'rb').read()
    sha = hashlib.sha256(data).hexdigest()
    if len(data) != prov.get('size') or sha != prov.get('sha256'):
        print('FAIL: exe size/sha256 mismatch (got size=%d sha256=%s)' % (len(data), sha))
        return 1
    print('exe verified: size=%d sha256=%s' % (len(data), sha))
    pe = pefile.PE(data=data, fast_load=True)
    ib = pe.OPTIONAL_HEADER.ImageBase
    md = capstone.Cs(capstone.CS_ARCH_X86, capstone.CS_MODE_64)
    bad = 0
    for fn in dossier.get('native_functions', []):
        va = int(fn['va'], 16)
        code = pe.get_data(va - ib, 32)
        ok = (hashlib.sha256(code).hexdigest() == fn['prefix32_sha256'] and code[:16].hex() == fn['first16_hex'])
        if not ok:
            bad += 1
            print('FAIL anchor %s %s' % (fn['va'], fn['symbol']))
            continue
        print('%s %s  [%s]' % ('OK ', fn['va'], fn['symbol']))
        if args.insns > 0:
            for ins in md.disasm(pe.get_data(va - ib, 0x100), va):
                print('    %016x  %-24s %s %s' % (ins.address, ins.bytes.hex(), ins.mnemonic, ins.op_str))
                if ins.address >= va + 0x4c:
                    break
    print('anchors=%d bad=%d' % (len(dossier.get('native_functions', [])), bad))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
