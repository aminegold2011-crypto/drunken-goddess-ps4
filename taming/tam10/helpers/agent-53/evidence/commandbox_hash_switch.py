#!/usr/bin/env python3
"""Verify CommandBox.HandleEntryClick string-switch hash constants against FNV-1a.

Used by agent-53 for the tam10 helper IL review. No external dependencies.
Constants below are copied from the recovered IL/ILSpy switch tree of
Reception.UI.CommandBox::HandleEntryClick.
"""
CASES = {
    "main.outfit": 3388498797,
    "main.touch": 4074256421,
    "main.order": 4248324906,
    "touch.cancel": 2633399888,
    "main.wait": 3037181223,
    "main.masturbate": 1550257394,
    "order.cancel": 1912448349,
    "outfit.cancel": 980729970,
    "main.quit": 1435502297,
}


def fnv1a_roslyn_string_hash(text: str) -> int:
    value = 2166136261
    for ch in text:
        value = ((value ^ ord(ch)) * 16777619) & 0xFFFFFFFF
    return value


def main() -> int:
    ok = True
    for text, expected in CASES.items():
        actual = fnv1a_roslyn_string_hash(text)
        same = actual == expected
        ok = ok and same
        print(f"{text:16s} il={expected:10d} fnv1a={actual:10d} match={same}")
    print("all_match=" + str(ok))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
