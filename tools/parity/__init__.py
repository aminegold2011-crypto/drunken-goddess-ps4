"""Golden trace parity harness for the Drunken Goddess Reflux PS4 port (p14).

Standard-library-only tooling shared by CI, p02 original captures, the p51/p20
port replay emitters and the p15-p20 port implementation tasks.  See
``docs/parity.md`` for the normative schema, tolerance rules and workflow.
"""

__all__ = [
    "schema",
    "diff",
    "goldens",
    "runner",
]
