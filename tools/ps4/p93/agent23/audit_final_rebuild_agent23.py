"""Independent audit of the canonical single-file v2.1 PKG rebuild (agent-23, p93 helper).

Reads the *extracted* payload + package report produced by a build (default
``<work>/final_build/...``) and re-hashes it against the staged movie manifest
and the a44 canonical report. Used by agent-23 on its own local rebuild
``ef46de0348d2bfc944677f74f1bf0444035d00765e466e35333711dff3f99be9``.

Usage:
    python audit_final_rebuild_agent23.py --work-dir C:/dgps4-a23/work \
        --out C:/dgps4-a23/work/audit_final_agent23.json
"""
import hashlib, json, os, re, sys
from collections import Counter

W = r'C:\dgps4-a23\work'
OUT = os.path.join(W, 'final_build', 'out')
UROOT = os.path.join(W, 'final_build', 'work', 'package-work', 'extract', 'uroot')
PEER = os.path.join(W, 'peers', 'p93_a44_final_p95p87_package-report.json')


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def walk_files(root):
    out = {}
    for dp, dn, fn in os.walk(root):
        for f in fn:
            fp = os.path.join(dp, f)
            out[os.path.relpath(fp, root).replace('\\', '/')] = fp
    return out


def main():
    global W, OUT, UROOT, PEER
    import argparse
    ap = argparse.ArgumentParser(description='Independent audit of the canonical single-file v2.1 rebuild (agent-23).')
    ap.add_argument('--work-dir', default=W)
    ap.add_argument('--out', default=None)
    args = ap.parse_args()
    W = args.work_dir
    OUT = os.path.join(W, 'final_build', 'out')
    UROOT = os.path.join(W, 'final_build', 'work', 'package-work', 'extract', 'uroot')
    PEER = os.path.join(W, 'peers', 'p93_a44_final_p95p87_package-report.json')
    res = {}
    pkg = os.path.join(OUT, 'IV0000-DGOD00001_00-DRUNKENGODDESS00.pkg')
    res['pkg'] = {'path': pkg, 'bytes': os.path.getsize(pkg), 'sha256': sha256_file(pkg)}
    with open(pkg, 'rb') as f:
        res['pkg']['magic'] = f.read(4).hex()

    r = json.load(open(os.path.join(OUT, 'package-report.json'), encoding='utf-8'))
    p = json.load(open(PEER, encoding='utf-8'))

    def lst(x):
        return {f['path']: f for f in x}

    of = lst(r['staging']['files'])
    pf = lst(p['staging']['files'])
    oe = lst(r['staging']['extras'])
    pe = lst(p['staging']['extras'])
    res['report'] = {
        'status': r.get('status'), 'mode': r.get('mode'), 'dry_run': r.get('dry_run'),
        'extra_asset_file_count': r.get('extra_asset_file_count'),
        'extra_asset_total_bytes': r.get('extra_asset_total_bytes'),
        'validation': r.get('validation'),
        'staging_files': len(of), 'staging_extras': len(oe),
        'peer_staging_files': len(pf), 'peer_staging_extras': len(pe),
        'files_missing_vs_peer': sorted(set(pf) - set(of)),
        'files_extra_vs_peer': sorted(set(of) - set(pf)),
        'files_hash_diff_vs_peer': sorted(k for k in set(of) & set(pf)
                                          if (of[k].get('sha256'), of[k].get('bytes')) != (pf[k].get('sha256'), pf[k].get('bytes'))),
        'extras_missing_vs_peer': sorted(set(pe) - set(oe)),
        'extras_extra_vs_peer': sorted(set(oe) - set(pe)),
        'extras_hash_diff_vs_peer': sorted(k for k in set(oe) & set(pe)
                                           if (oe[k].get('sha256'), oe[k].get('bytes')) != (pe[k].get('sha256'), pe[k].get('bytes'))),
        'extra_kinds': dict(Counter(e.get('kind') for e in r['staging']['extras'])),
    }
    res['report']['files_hash_diff_vs_peer_detail'] = [
        (k, of[k].get('sha256'), of[k].get('bytes'), pf[k].get('sha256'), pf[k].get('bytes'))
        for k in res['report']['files_hash_diff_vs_peer']]

    # uroot
    uf = walk_files(UROOT)
    res['uroot'] = {'count': len(uf), 'bytes': sum(os.path.getsize(v) for v in uf.values())}
    uset = set(uf)
    res['uroot']['in_report_not_uroot'] = sorted(set(of) - uset)
    res['uroot']['in_uroot_not_report'] = sorted(uset - set(of))
    # verify actual hashes of every uroot file present in report
    mism = []
    checked = 0
    for k, fp in sorted(uf.items()):
        if k in of:
            checked += 1
            h = sha256_file(fp)
            if h != of[k].get('sha256') or os.path.getsize(fp) != of[k].get('bytes'):
                mism.append((k, h, os.path.getsize(fp), of[k].get('sha256'), of[k].get('bytes')))
    res['uroot']['hashed_against_report'] = checked
    res['uroot']['hash_mismatches'] = mism
    res['uroot']['not_in_report_sample'] = sorted(uset - set(of))[:20]
    # subdir counts
    res['uroot']['top_dirs'] = dict(Counter(k.split('/')[0] for k in uf))
    # extras dirs
    res['report']['extra_top_dirs'] = dict(Counter(k.split('/')[0] for k in oe))

    # boot pins
    pins = {
        'analysis/gameplay/blueprint_probe.json': 'f65d1295f70028d79c125ce370d10f20cff5c79fef6c9543f98d83f7754a92f9',
        'analysis/gameplay/extracted/event_scripts/title.json': 'f393fbe3eca5bf17a26304eeb232956f08a7791f76efb6e202af200c9a03756d',
        'analysis/video/video_inventory.json': 'a706f8b9012a70c7389b613f1ea1e422e86ceb462394071f8036afc786080817',
    }
    boot = {}
    for k, exp in pins.items():
        rel = k.replace('analysis/', '', 1)
        cand = uf.get(k) or uf.get(rel) or uf.get('assets/' + rel) or uf.get('movies/' + rel)
        got = sha256_file(cand) if cand else None
        boot[k] = {'found_at': os.path.relpath(cand, UROOT).replace('\\', '/') if cand else None,
                   'sha256': got, 'bytes': os.path.getsize(cand) if cand else None, 'ok': got == exp}
    res['boot_pins'] = boot

    # manifests
    mani = {}
    for k, fp in sorted(uf.items()):
        if k.endswith('prepared_movies_manifest.json'):
            mani[k] = {'sha256': sha256_file(fp), 'bytes': os.path.getsize(fp)}
    res['manifests'] = mani
    mpath = uf.get('movies/prepared_movies_manifest.json')
    mv = json.load(open(mpath, encoding='utf-8'))
    res['manifest_summary'] = mv.get('summary')
    res['manifest_schema'] = mv.get('schema')
    res['manifest_policy'] = mv.get('policy')
    res['manifest_top_keys'] = sorted(mv.keys())
    vids = mv.get('videos') or mv.get('movies') or []
    res['manifest_videos_count'] = len(vids)
    res['manifest_video_keys'] = sorted(vids[0].keys()) if vids else []
    res['manifest_all_1280x720'] = all((v.get('output') or v).get('width') == 1280 and (v.get('output') or v).get('height') == 720 for v in vids)
    # compare manifest videos to video_inventory
    vi = json.load(open(uf['analysis/video/video_inventory.json'], encoding='utf-8'))
    vim = {m['name']: m for m in vi['movies']}
    res['video_inventory'] = {'summary': vi.get('summary'), 'top_keys': sorted(vi.keys()), 'movie_count': len(vi['movies'])}
    by_name = {}
    for v in vids:
        # find name field
        name = v.get('name') or (v.get('input') or {}).get('name') or os.path.splitext(os.path.basename(v.get('source_relpath', '')))[0]
        by_name[name] = v
    match = 0
    vdetail = []
    for name, v in by_name.items():
        o = vim.get(name)
        if not o:
            vdetail.append((name, 'missing-in-inventory')); continue
        inp = v.get('input') or {}
        ok = inp.get('sha256') == o.get('sha256') and inp.get('bytes') == o.get('data_size')
        if ok: match += 1
        else: vdetail.append((name, {k: inp.get(k) for k in ('sha256', 'bytes')}, {k: o.get(k) for k in ('sha256', 'data_size')}))
    res['manifest_vs_video_inventory'] = {'matched': match, 'total': len(vids), 'diffs': vdetail[:10]}
    # verify videos present on disk and sizes/hashes
    mv_missing = []
    mv_mismatch = []
    for v in vids:
        for fld in ('output_relpath', 'app0_path', 'output_path'):
            pass
        outp = v.get('output') or {}
        rel = v.get('output_relpath') or outp.get('relpath') or v.get('app0_path')
        if rel and rel.startswith('/app0/'):
            rel = rel[len('/app0/'):]
        if not rel:
            continue
        fp = uf.get(rel)
        if not fp or not os.path.exists(fp):
            mv_missing.append(rel); continue
        op = v.get('output_path') or outp.get('path')
        # we only compare size and optional sha
        if outp.get('bytes') and os.path.getsize(fp) != outp.get('bytes'):
            mv_mismatch.append((rel, os.path.getsize(fp), outp.get('bytes')))
        if outp.get('sha256') and sha256_file(fp) != outp.get('sha256'):
            mv_mismatch.append((rel, 'sha'))
    res['manifest_outputs'] = {'missing': mv_missing[:10], 'mismatch': mv_mismatch[:10], 'n_missing': len(mv_missing), 'n_mismatch': len(mv_mismatch)}
    res['movie_dirs'] = {d: sum(1 for k in uf if k.startswith(d)) for d in ('movies/', 'assets/video/')}
    # independent end-to-end output hash proof: every manifest output must match BOTH shipped copies
    path_checks_ok = 0
    path_checks_bad = []
    for v in vids:
        out = v.get('output') or {}
        for rel in (v.get('output_relpath'), v.get('app0_path', '').replace('/app0/', '', 1)):
            fp = uf.get(rel)
            if not fp:
                path_checks_bad.append([rel, 'missing']); continue
            b = open(fp, 'rb').read()
            if hashlib.sha256(b).hexdigest() != out.get('sha256') or len(b) != out.get('bytes'):
                path_checks_bad.append([rel, 'mismatch']); continue
            path_checks_ok += 1
    res['video_output_byte_checks'] = {'ok': path_checks_ok, 'expected': len(vids) * 2, 'bad': path_checks_bad[:10]}
    from collections import Counter as _C
    res['manifest_input_resolutions'] = dict(_C(f"{v['input']['width']}x{v['input']['height']}" for v in vids))
    # sample video record
    res['sample_video'] = vids[0] if vids else None

    # shaders
    sh = {k: {'sha256': sha256_file(fp), 'bytes': os.path.getsize(fp)} for k, fp in sorted(uf.items()) if k.startswith('assets/shaders/') or '/shaders/' in k and k.endswith(('.sb', '.json'))}
    res['shaders'] = sh

    # ELF audit
    elf = open(os.path.join(W, 'elfs', 'fixed_a1b86d9f.elf'), 'rb').read()
    res['elf'] = {
        'sha256': hashlib.sha256(elf).hexdigest(), 'bytes': len(elf), 'magic': elf[:4].hex(),
        'count_C_slash': elf.count(b'C:/'), 'count_program_files': elf.count(b'Program Files'),
        'count_git_app0': elf.count(b'Program Files/Git/app0'),
        'occurrences_app0_shader_dir': [m.start() for m in re.finditer(re.escape(b'/app0/assets/shaders'), elf)],
        'app0_shader_dir_nul_wrapped': [
            elf[m.start() - 1:m.start()] == b'\x00' and elf[m.start() + len(b'/app0/assets/shaders'):m.start() + len(b'/app0/assets/shaders') + 1] == b'\x00'
            for m in re.finditer(re.escape(b'/app0/assets/shaders'), elf)],
        'distinct_app0_refs': sorted(set(m.group().decode('latin1') for m in re.finditer(rb'/app0/[A-Za-z0-9_./-]+', elf))),
        'count_app0_refs': len(list(re.finditer(rb'/app0/', elf))),
        'count_WelsCreateDecoder': elf.count(b'WelsCreateDecoder'),
        'count_ps4OpenH264': elf.count(b'ps4OpenH264'),
        'count_createPs4VideoDecodeHook': elf.count(b'createPs4VideoDecodeHook'),
    }
    # eboot audit (ours + a44 report)
    ebp = uf.get('eboot.bin')
    if ebp:
        eb = open(ebp, 'rb').read()
        res['eboot'] = {
            'sha256': hashlib.sha256(eb).hexdigest(), 'bytes': len(eb), 'magic': eb[:4].hex(),
            'count_git_app0': eb.count(b'Program Files/Git/app0'), 'count_program_files': eb.count(b'Program Files'),
            'count_C_slash': eb.count(b'C:/'),
            'C_slash_contexts': [eb[max(0, m.start() - 20):m.start() + 90].decode('latin1', 'replace') for m in re.finditer(re.escape(b'C:/'), eb)][:10],
            'app0_shader_dir_offsets': [m.start() for m in re.finditer(re.escape(b'/app0/assets/shaders'), eb)],
            'app0_shader_dir_nul_wrapped': [
                eb[m.start() - 1:m.start()] == b'\x00' and eb[m.start() + len(b'/app0/assets/shaders'):m.start() + len(b'/app0/assets/shaders') + 1] == b'\x00'
                for m in re.finditer(re.escape(b'/app0/assets/shaders'), eb)],
            'count_WelsCreateDecoder': eb.count(b'WelsCreateDecoder'),
        }
    # a44 metadata values for comparison
    res['peer_a44'] = {
        'pkg_sha256': p['package']['sha256'], 'pkg_bytes': p['package']['bytes'],
        'pkg_md5_note': None,
        'elf_sha256': p['app']['elf']['sha256'], 'elf_bytes': p['app']['elf']['bytes'],
        'eboot_sha256': p['app']['eboot']['sha256'], 'eboot_bytes': p['app']['eboot']['bytes'],
        'extra_asset_file_count': p.get('extra_asset_file_count'), 'extra_asset_total_bytes': p.get('extra_asset_total_bytes'),
        'gp4_sha256': p['package']['gp4']['sha256'],
        'validation': p.get('validation'),
    }
    outp = args.out or os.path.join(W, 'audit_final_agent23.json')
    json.dump(res, open(outp, 'w', encoding='utf-8'), indent=1, default=str)
    print('wrote', outp)
    # short summary
    print('pkg', res['pkg']['bytes'], res['pkg']['sha256'], res['pkg']['magic'])
    print('report', {k: v for k, v in res['report'].items() if k not in ('extra_kinds',)})
    print('extra_kinds', res['report']['extra_kinds'], 'extra_top_dirs', res['report']['extra_top_dirs'])
    print('uroot', res['uroot']['count'], res['uroot']['bytes'], 'top_dirs', res['uroot']['top_dirs'])
    print('in_report_not_uroot', len(res['uroot']['in_report_not_uroot']), res['uroot']['in_report_not_uroot'][:8])
    print('in_uroot_not_report', len(res['uroot']['in_uroot_not_report']), res['uroot']['in_uroot_not_report'][:12])
    print('hashed', res['uroot']['hashed_against_report'], 'mism', len(res['uroot']['hash_mismatches']))
    print('boot', {k: (v['ok'], v['found_at'], v['bytes']) for k, v in res['boot_pins'].items()})
    print('manifests', res['manifests'])
    print('manifest summary keys', list((res['manifest_summary'] or {}).keys())[:20])
    print('manifest videos', res['manifest_videos_count'], 'all1280', res['manifest_all_1280x720'], 'vs inv', res['manifest_vs_video_inventory'])
    print('manifest_outputs', res['manifest_outputs'], 'movie_dirs', res['movie_dirs'])
    print('video_output_byte_checks', res['video_output_byte_checks'], 'input_resolutions', res['manifest_input_resolutions'])
    print('shaders', len(res['shaders']), list(res['shaders'].keys()))
    print('elf', {k: v for k, v in res['elf'].items() if k not in ('distinct_app0_refs',)})
    print('elf app0 refs', res['elf']['distinct_app0_refs'])
    print('eboot', res.get('eboot'))


if __name__ == '__main__':
    main()
