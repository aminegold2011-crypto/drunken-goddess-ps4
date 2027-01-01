#!/usr/bin/env python3
"""Generate the tam13 fresh combined-tree ranking from compile_real.py outputs."""
import argparse, collections, hashlib, json, re, sys
from pathlib import Path

NOTE_RX = re.compile(r'NoteDecompilerIssue\("([^"]*)"\)')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--combined-json', required=True, help='compile_real.py JSON of raw combined tree (13968 err baseline)')
    ap.add_argument('--merged-json', required=True, help='compile_real.py JSON of merged clean tree (base + tam09+tam10+tam11 overrides)')
    ap.add_argument('--merged-root', required=True, help='merged source tree on disk (for per-file notes/lines)')
    ap.add_argument('--out', required=True)
    ap.add_argument('--overrides-roots', nargs='*', default=[], help='dirs overlaid on combined to make merged (for provenance hashes)')
    args = ap.parse_args()

    b = json.loads(Path(args.combined_json).read_text(encoding='utf-8'))
    m = json.loads(Path(args.merged_json).read_text(encoding='utf-8'))
    root = Path(args.merged_root)
    files = sorted(p.relative_to(root).as_posix() for p in root.rglob('*.cs'))
    rows = []
    # which files come from overrides?
    ov = {}
    for d in args.overrides_roots:
        dd = Path(d)
        for p in dd.rglob('*.cs'):
            rel = p.relative_to(dd).as_posix()
            ov[rel] = hashlib.sha256(p.read_bytes()).hexdigest()
    for rel in files:
        p = root / rel
        txt = p.read_text(encoding='utf-8', errors='replace')
        notes = len(NOTE_RX.findall(txt))
        notec = collections.Counter()
        for n in NOTE_RX.findall(txt):
            n2 = re.sub(r'@[0-9A-Fa-f]+', '@ADDR', re.sub(r'\[[^\]]*\]', '[...]', n))
            notec[n2] += 1
        rows.append({
            'path': rel,
            'before_errors': b['per_file_errors'].get(rel, 0),
            'before_markers': b['per_file_markers'].get(rel, 0),
            'merged_errors': m['per_file_errors'].get(rel, 0),
            'merged_markers': m['per_file_markers'].get(rel, 0),
            'merged_lines': len(txt.splitlines()),
            'merged_note_calls': notes,
            'merged_override_sha256': ov.get(rel),
            'note_kinds': dict(notec.most_common()),
        })
    ranked = sorted([r for r in rows if r['merged_errors'] > 0], key=lambda r: (-r['merged_errors'], -r['merged_markers'], r['path']))
    out = {
        'task': 'tam13',
        'baseline': 'combined = raw388 + tam02 overrides + tam02 wip_partial (calibrated == tam09/tam10/tam11 baseline 13968/139/249/226)',
        'merged': 'combined + tam09 (2) + tam10 (12) + tam11 (10) clean overrides',
        'combined_summary': {k: b[k] for k in ('rc', 'sources', 'refs', 'errors', 'files_with_errors', 'files_zero_error', 'files_zero_error_zero_markers')},
        'merged_summary': {k: m[k] for k in ('rc', 'sources', 'refs', 'errors', 'files_with_errors', 'files_zero_error', 'files_zero_error_zero_markers')},
        'combined_markers_total': sum(b['per_file_markers'].values()),
        'merged_markers_total': sum(m['per_file_markers'].values()),
        'files_total': len(rows),
        'files_with_errors_after_merged': len(ranked),
        'ranking': ranked,
    }
    Path(args.out).write_text(json.dumps(out, indent=1), encoding='utf-8')
    print(f"files={len(rows)} ranked_with_errors={len(ranked)} before={b['errors']} after={m['errors']} markers_before={out['combined_markers_total']} markers_after={out['merged_markers_total']}")


if __name__ == '__main__':
    main()
