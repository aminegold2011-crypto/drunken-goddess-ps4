# agent-23 p93 helper tools — independent verification of the v2.1 final PKG

Stdlib-only Python 3.10+ scripts used by agent-23 on its own reproducible
rebuild (`ef46de03…`, payload-equivalent to the owner's canonical `c1d9a22a…`
except for the path-dependent `eboot.bin`). They contain no secrets and never
download or upload anything. Default paths assume `C:/dgps4-a23/work` and the
original game under `C:/dgps4-cache/original/PUKEY_GODDESS_SHOT_TRICK`; all
are overridable with `--work-dir` / `--original-dir`.

| File | Purpose |
| --- | --- |
| `audit_final_rebuild_agent23.py` | Re-hashes the extracted `/app0` payload, build-info, 3x manifest copies, 85 manifest outputs (both copies), boot pins, 7 GNM shaders, and compares staging against the a44 canonical report. |
| `crash_chain_boot_slice_agent23.py` | Runs the host boot-slice CLI on hardlink clones of the payload: full, minus the 3 boot files, plus each file singly, restored — proving each crash-fix boot file is required. |
| `elf_compare_agent23.py` | Compares the rejected `be81fbd2` ELF (mangled host shader dir) with the canonical `a1b86d9f` ELF and disassembles `default_ps4_shader_dir()`. |
| `orig_bytes_check_agent23.py` | Proves the 85 transcoded movies derive byte-for-byte from the original game's `.pak`/`.ucas` and match the staged manifest; confirms original boot assets exist. |

Evidence JSONs produced by these runs are committed under
`reports/evidence/p93/agent23/`; narrative and commands are in
`reports/helpers/p93-agent-23.md`.

Re-running requires the local artifacts described in that report (extracted
`uroot`, `dg_boot_slice_cli.exe`, the bad/canonical ELF copies, and the
original game cache). No binary is committed.
