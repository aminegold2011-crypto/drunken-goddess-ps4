#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Verify/extract Kismet citations in the p40 dossier from a fresh state probe JSON.

Usage:
  python tools/rev/extract_bar_kismet_cites.py --probe p40_state_probe.json \
      [--dossier analysis/rev/bar_state_machine_functions.json] [--show]

The probe JSON is produced by:
  dotnet run --project tools/gameplay/state_probe -c Release --no-build -- \
      --mappings <usmap> --out p40_state_probe.json --assets @<listfile>
The probe is NOT committed (derived from original game assets). This script
re-derives each cited expression (asset basename | function | @offset | expression)
and checks it exists verbatim/prefix in the probe, then prints a per-transition count.
"""
import argparse
import json
import os
import re
import sys


def normalize_expr(expr):
    return re.sub(r'\s+', ' ', expr.strip())


def load_probe(path):
    probe = json.load(open(path, encoding='utf-8'))
    assets = {}
    for a in probe.get('assets', []):
        ap = a.get('asset_path')
        if not ap:
            continue
        assets[ap.split('/')[-1]] = a
    return probe, assets


def find_expr(assets, asset, fn, off, expr_prefix):
    a = assets.get(asset)
    if a is None:
        return 'asset-not-found'
    ex = [e for e in a.get('exports', []) if e['name'] == fn and e.get('kismet')]
    if not ex:
        return 'function-not-found'
    for line in ex[0]['kismet']:
        m = re.match(r'([^@]+)@(\d+)\s+(.*)$', line)
        if not m:
            continue
        if m.group(2) != off.lstrip('@'):
            continue
        actual = normalize_expr(m.group(3))
        n = min(len(actual), len(expr_prefix), 60)
        if actual[:n] == expr_prefix[:n]:
            return 'ok'
        return 'text-mismatch'
    return 'offset-not-found'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--probe', required=True)
    ap.add_argument('--dossier', default=os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                                                     'analysis', 'rev', 'bar_state_machine_functions.json'))
    ap.add_argument('--show', action='store_true', help='print every citation result')
    args = ap.parse_args()
    dossier = json.load(open(args.dossier, encoding='utf-8'))
    probe, assets = load_probe(args.probe)
    print('probe: schema=%s tool=%s loaded=%s failed=%s assets=%d' % (
        probe.get('schema'), probe.get('tool'), probe.get('loaded_count'), probe.get('failed_count'), len(assets)))
    ok = bad = total = 0
    for x in dossier.get('transition_dossiers', []):
        n_ok = n_bad = 0
        for c in x.get('kismet_cites', []):
            parts = [p.strip() for p in c.split('|', 3)]
            if len(parts) != 4:
                n_bad += 1
                continue
            asset, fn, off, expr = parts
            res = find_expr(assets, asset, fn, off, expr)
            total += 1
            if res == 'ok':
                ok += 1
                n_ok += 1
            else:
                bad += 1
                n_bad += 1
                print('FAIL %s: %s | %s | %s -> %s' % (x['id'], asset, fn, off, res))
            if args.show:
                print('%s %s %s | %s | %s | %s' % ('OK ' if res == 'ok' else 'BAD', x['id'], res, asset, fn, off))
        print('%s: cites_ok=%d cites_bad=%d' % (x['id'], n_ok, n_bad))
    print('TOTAL cites=%d ok=%d bad=%d' % (total, ok, bad))
    if total == 0 or bad:
        return 1
    print('PASS: all dossier kismet citations re-derived from probe')
    return 0


if __name__ == '__main__':
    sys.exit(main())
