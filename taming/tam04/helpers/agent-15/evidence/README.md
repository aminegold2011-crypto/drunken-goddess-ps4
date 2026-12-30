# Evidence index — tam04 agent-15

All runs on agent-15 RDP (Windows, Python 3.12.10, stdlib only). Paths under
`C:\taming\` are local analysis scratch, not committed assets.

| File | What it records |
|---|---|
| `build-original-8a.txt`, `build-original-main.txt` | Owner `build_patch.py` @ `259a48c` run on fresh `8a37e22` and `4fcdb10` prepared projects. |
| `build-proposed-fix-8a.txt`, `build-proposed-fix-main.txt` | Proposed fixed `build_patch.py` on copies (`C:\taming\own-fixed`), tested only locally. |
| `prepare-8a37e22.log`, `prepare-4fcdb10.log` | Fresh `prepare_project.py` outputs (`dropped=4` vs `dropped=5`). |
| `prepare-reproducibility.txt` | Second prepare run is byte-identical to earlier fresh prepare on both CI revisions; `.cs`/meta counts. |
| `ci-diff-8a37e22..4fcdb10.patch` | Only 3 CI scripts changed between owner baseline and main (`prepare_project.py`, `validate_taming_project.py`, `verify_recovered_scripts.py`). |
| `validate-*.txt` / `validate-*.json` | `validate_taming_project.py` runs: 8a/8a (1 upstream error), 4fcdb10/main-owner (2 errors incl. orphan `.cs.meta`), 4fcdb10/main-fixed (1 upstream error). |
| `owner-verify-*.txt` / `.json` | Owner `verify_project.py` runs, original vs proposed fixed copy, on 8a, main-old, main-fixed. |
| `independent-verify-*.txt` / `.json` | Agent-15 independent verifier runs on 8a owner overlay (PASS 149), 4fcdb10 owner overlay (FAIL 151/11), 4fcdb10 original-build rebuild (FAIL 149/5), 4fcdb10 proposed-fix rebuild (PASS 149). |
| `mutations-8a.json`, `mutations-summary.txt` | 26 mutation cases; 24 detected by both; 2 informational gaps missed by owner verifier and caught by independent; golden tree restored identical. |
| `hashes-and-manifest-fields.txt` | Artifact/overlay/manifest sha256s, baseline metadata fields, 95-vs-96 asset diff, verifier summaries, mutation summary. |
| `owner-fix-proposal.patch` | Proposed owner-script diff (`taming/tam04/build_patch.py`, `taming/tam04/verify_project.py`); tested locally, not applied to owner files. |
