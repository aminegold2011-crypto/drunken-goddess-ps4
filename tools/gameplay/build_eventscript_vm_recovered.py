#!/usr/bin/env python3
"""Build the recovered EventScript VM + command handler dossier (task p09).

Deterministic, offline builder. Consumes committed derived inputs:

  analysis/gameplay/eventscript_vm_inputs.json   (exe-derived VM/handler/observed inputs)
  analysis/gameplay/event_scripts_decoded.json  (126 decoded scripts, authoritative for validation)
  analysis/gameplay/event_command_schema.json   (215 UClass schemas)
  analysis/gameplay/event_command_handlers.json (prior r27 handler catalog, summary only)

and emits:

  analysis/gameplay/eventscript_vm_recovered.json  (dgps4.eventscript_vm_recovered/1)
  docs/gameplay/eventscript_vm_recovered.md
  tests/vectors/eventscript_vm_vectors.json        (dgps4.eventscript_vm_vectors/1)

No original game binaries or media are read or written.
Use --check to verify committed outputs are byte-identical to a fresh rebuild.

Usage:
  python tools/gameplay/build_eventscript_vm_recovered.py
  python tools/gameplay/build_eventscript_vm_recovered.py --check
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from vm_recovered_assemble import build_recovered  # noqa: E402
from vm_recovered_core import load_json, sha256_file  # noqa: E402
from vm_recovered_docs import render_markdown  # noqa: E402
from vm_recovered_vectors import build_vectors  # noqa: E402

REPO_ROOT = HERE.parents[1]
DEFAULT_INPUTS = REPO_ROOT / 'analysis' / 'gameplay' / 'eventscript_vm_inputs.json'
DEFAULT_DECODED = REPO_ROOT / 'analysis' / 'gameplay' / 'event_scripts_decoded.json'
DEFAULT_SCHEMA = REPO_ROOT / 'analysis' / 'gameplay' / 'event_command_schema.json'
DEFAULT_HANDLERS = REPO_ROOT / 'analysis' / 'gameplay' / 'event_command_handlers.json'
DEFAULT_JSON_OUT = REPO_ROOT / 'analysis' / 'gameplay' / 'eventscript_vm_recovered.json'
DEFAULT_MD_OUT = REPO_ROOT / 'docs' / 'gameplay' / 'eventscript_vm_recovered.md'
DEFAULT_VECTORS_OUT = REPO_ROOT / 'tests' / 'vectors' / 'eventscript_vm_vectors.json'
BUILDER_REL = 'tools/gameplay/build_eventscript_vm_recovered.py'


def json_bytes(obj) -> bytes:
    return (json.dumps(obj, indent=1, ensure_ascii=False) + '\n').encode('utf-8')


def build_outputs(inputs_path=DEFAULT_INPUTS, decoded_path=DEFAULT_DECODED,
                  schema_path=DEFAULT_SCHEMA, handlers_path=DEFAULT_HANDLERS):
    inputs = load_json(inputs_path)
    decoded = load_json(decoded_path)
    schema = load_json(schema_path)
    handlers = load_json(handlers_path)
    source_hashes = {
        'algorithm': 'sha256',
        'committed_inputs': {
            'analysis/gameplay/eventscript_vm_inputs.json': {
                'sha256': sha256_file(inputs_path), 'bytes': inputs_path.stat().st_size,
            },
            'analysis/gameplay/event_scripts_decoded.json': {
                'sha256': sha256_file(decoded_path), 'bytes': decoded_path.stat().st_size,
            },
            'analysis/gameplay/event_command_schema.json': {
                'sha256': sha256_file(schema_path), 'bytes': schema_path.stat().st_size,
            },
            'analysis/gameplay/event_command_handlers.json': {
                'sha256': sha256_file(handlers_path), 'bytes': handlers_path.stat().st_size,
            },
        },
        'builder': {
            'path': BUILDER_REL,
            'sha256': sha256_file(Path(__file__).resolve()),
            'helper_modules': {
                'tools/gameplay/vm_recovered_core.py': sha256_file(HERE / 'vm_recovered_core.py'),
                'tools/gameplay/vm_recovered_assemble.py': sha256_file(HERE / 'vm_recovered_assemble.py'),
                'tools/gameplay/vm_recovered_vectors.py': sha256_file(HERE / 'vm_recovered_vectors.py'),
                'tools/gameplay/vm_recovered_docs.py': sha256_file(HERE / 'vm_recovered_docs.py'),
            },
        },
    }
    recovered = build_recovered(inputs, decoded, schema, handlers, source_hashes)
    vectors = build_vectors(recovered, decoded, decoded_path)
    md = render_markdown(recovered, vectors)
    return {
        'recovered': recovered,
        'vectors': vectors,
        'json_bytes': json_bytes(recovered),
        'vectors_bytes': json_bytes(vectors),
        'md_bytes': md.encode('utf-8'),
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--check', action='store_true', help='verify committed outputs match a fresh rebuild')
    ap.add_argument('--inputs', type=Path, default=DEFAULT_INPUTS)
    ap.add_argument('--decoded', type=Path, default=DEFAULT_DECODED)
    ap.add_argument('--schema', type=Path, default=DEFAULT_SCHEMA)
    ap.add_argument('--handlers', type=Path, default=DEFAULT_HANDLERS)
    ap.add_argument('--json-out', type=Path, default=DEFAULT_JSON_OUT)
    ap.add_argument('--md-out', type=Path, default=DEFAULT_MD_OUT)
    ap.add_argument('--vectors-out', type=Path, default=DEFAULT_VECTORS_OUT)
    args = ap.parse_args(argv)
    out = build_outputs(args.inputs, args.decoded, args.schema, args.handlers)
    targets = [
        (args.json_out, out['json_bytes']),
        (args.md_out, out['md_bytes']),
        (args.vectors_out, out['vectors_bytes']),
    ]
    ok = True
    for path, data in targets:
        if args.check:
            same = path.exists() and path.read_bytes() == data
            print(('OK   ' if same else 'DIFF ') + str(path.relative_to(REPO_ROOT)) +
                  ' bytes=%d sha256=%s' % (len(data), __import__('hashlib').sha256(data).hexdigest()))
            ok = ok and same
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            print('wrote %s bytes=%d sha256=%s' % (path.relative_to(REPO_ROOT), len(data),
                                                   __import__('hashlib').sha256(data).hexdigest()))
    r = out['recovered']
    v = out['vectors']
    print('summary: scripts=%d valid=%s commands=%d conditions=%d vm_core=%d opcode_vectors=%d behavioral=%d vectors_total=%d' % (
        r['summary'].get('scripts') or r['validation_126_scripts']['validated_scripts'],
        r['validation_126_scripts']['status'], len(r['commands']), len(r['conditions']),
        len(r['execution_model']['vm_core']), v['counts']['opcode_vectors_total'],
        v['counts']['behavioral_vectors'], v['counts']['total_vectors']))
    return 0 if (ok or not args.check) else 1


if __name__ == '__main__':
    raise SystemExit(main())
