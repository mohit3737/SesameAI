"""
Translation Completeness Validator for SesameAI.
Checks that every key exists in gu, hi, and en with non-empty strings.
"""
from __future__ import annotations

from typing import Dict, List
from translations import get_all_bundles


def find_missing_translations() -> Dict[str, List[str]]:
    """Return mapping of lang_code -> list of missing or empty keys."""
    bundles = get_all_bundles()
    all_keys = set()
    for b in bundles.values():
        all_keys.update(b.keys())

    issues: Dict[str, List[str]] = {}
    for lang, b in bundles.items():
        missing = sorted(k for k in all_keys if k not in b or not str(b[k]).strip())
        if missing:
            issues[lang] = missing
    return issues


if __name__ == "__main__":
    problems = find_missing_translations()
    if problems:
        for lang, keys in problems.items():
            print(f"[{lang}] Missing keys ({len(keys)}): {keys}")
        raise SystemExit(1)
    print("All translation keys are 100% complete across gu, hi, and en!")
