"""Compare freshly written manifests with those in expected_results/.

Usage: python verify_results.py
Each value is compared at the precision at which it is reported in the article.
"""
import json
import os
import sys


def same(a, b, decimals):
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y, decimals) for x, y in zip(a, b))
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return round(float(a), decimals) == round(float(b), decimals)
    return a == b


failed = False
for name in ("results_manifest.json", "results_manifest_r2.json"):
    if not os.path.exists(name):
        print(f"{name}: not found (run the corresponding notebook first)")
        failed = True
        continue
    fresh = json.load(open(name))
    expected = json.load(open(os.path.join("expected_results", name)))
    keys = [k for k in expected if not k.startswith("_")]
    bad = []
    for key in keys:
        got = fresh.get(key)
        exp = expected[key]
        if got is None or not same(got["value"], exp["value"], exp["decimals"]):
            bad.append((key, exp["value"], None if got is None else got["value"]))
    print(f"{name}: {len(keys) - len(bad)} of {len(keys)} reported values reproduced.")
    for key, e, g in bad:
        print(f"  MISMATCH {key}: expected {e}, got {g}")
    failed = failed or bool(bad)
sys.exit(1 if failed else 0)
