"""Compare the rejected be81fbd2 GNM ELF with the canonical fixed a1b86d9f ELF (agent-23, p93 helper).

Scans raw bytes for the MSYS-mangled host shader directory
``C:/Program Files/Git/app0/assets/shaders`` and the clean PS4
``/app0/assets/shaders`` token, records file offsets/NUL-wrapping, and
disassembles ``dg::render::default_ps4_shader_dir()`` with objdump to tie the
host string to the ``movups`` immediate load.

Usage:
    python elf_compare_agent23.py --work-dir C:/dgps4-a23/work \
        --out C:/dgps4-a23/work/elf_compare_agent23.json
"""
import hashlib, json, os, re, subprocess

import argparse
_ap = argparse.ArgumentParser(description='Compare bad be81fbd2 vs canonical fixed GNM ELF shader-dir tokens (agent-23).')
_ap.add_argument('--work-dir', default=r'C:\dgps4-a23\work')
_ap.add_argument('--out', default=None)
_args = _ap.parse_args()
W = _args.work_dir
ELFS = {
    'bad_be81fbd2_a30xfer': os.path.join(W, 'a30xfer', 'drunken_goddess.elf'),
    'canonical_a1b86d9f': os.path.join(W, 'elfs', 'fixed_a1b86d9f.elf'),
    'fallback_f5f288ed': os.path.join(W, 'elfs', 'fixed_f5f288ed.elf'),
}
TOK = b'/app0/assets/shaders'
HOST = b'C:/Program Files/Git/app0/assets/shaders'
res = {}
for label, p in ELFS.items():
    if not os.path.exists(p):
        res[label] = {'missing': p}; continue
    b = open(p, 'rb').read()
    r = {
        'path': p, 'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest(),
        'count_C_slash': b.count(b'C:/'), 'count_program_files': b.count(b'Program Files'),
        'count_git_app0': b.count(b'Program Files/Git/app0'),
        'count_clean_app0_shader_dir': b.count(TOK), 'count_host_shader_dir': b.count(HOST),
        'shader_dir_occurrences': [],
        'count_WelsCreateDecoder': b.count(b'WelsCreateDecoder'),
        'count_ps4OpenH264': b.count(b'ps4OpenH264'),
    }
    for m in re.finditer(re.escape(TOK), b):
        off = m.start()
        r['shader_dir_occurrences'].append({
            'file_offset': off, 'file_offset_hex': hex(off),
            'nul_before': off > 0 and b[off - 1:off] == b'\x00',
            'nul_after': b[off + len(TOK):off + len(TOK) + 1] == b'\x00',
            'context': b[max(0, off - 32):off + len(TOK) + 16].decode('latin1', 'replace'),
            'in_host_mangled_string': b[max(0, off - len(b'C:/Program Files/Git')):off] == b'C:/Program Files/Git',
        })
    m = re.search(re.escape(HOST), b)
    if m:
        r['host_shader_dir'] = {'file_offset': m.start(), 'file_offset_hex': hex(m.start()),
                                'context': b[m.start() - 8:m.start() + len(HOST) + 16].decode('latin1', 'replace')}
    try:
        out = subprocess.run(['objdump', '-d', '--disassemble=_ZN2dg6render22default_ps4_shader_dirEv', p],
                             capture_output=True, text=True, timeout=60)
        r['default_ps4_shader_dir_disasm'] = [l for l in out.stdout.splitlines() if l.strip()][:80]
    except Exception as e:
        r['default_ps4_shader_dir_disasm_error'] = str(e)
    res[label] = r

outp = _args.out or os.path.join(W, 'elf_compare_agent23.json')
json.dump(res, open(outp, 'w', encoding='utf-8'), indent=1)
for k, v in res.items():
    print('==', k, v.get('bytes'), v.get('sha256'))
    print('   C:/', v.get('count_C_slash'), 'ProgramFiles', v.get('count_program_files'), 'host_shader', v.get('count_host_shader_dir'),
          'clean_tok', v.get('count_clean_app0_shader_dir'), 'Wels', v.get('count_WelsCreateDecoder'))
    for o in v.get('shader_dir_occurrences', []):
        print('   tok', o['file_offset_hex'], 'nul', o['nul_before'], o['nul_after'], 'host', o['in_host_mangled_string'])
    if v.get('host_shader_dir'):
        print('   host at', v['host_shader_dir']['file_offset_hex'], repr(v['host_shader_dir']['context']))
    dis = v.get('default_ps4_shader_dir_disasm', [])
    hits = [l.strip() for l in dis if '52d030' in l or 'movups' in l or 'movaps' in l or 'movabs' in l]
    for h in hits[:6]:
        print('   insn:', h)
