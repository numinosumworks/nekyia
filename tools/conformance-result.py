"""Reads the output of the official tests. A green result alone is not enough: this also fails when
fewer core tests ran than expected."""
import re
import sys

EXPECTED_RUNS = 50
results = {name: state for state, name in re.findall(r"^    --- (\w+): TestConformance/(\w+) ", open(sys.argv[1]).read(), re.M)}
ran = [name for name, state in results.items() if state != "SKIP"]
failed = [name for name, state in results.items() if state == "FAIL"]
for name in failed:
    print(f"FAILED: {name}")
print(f"{len(ran)} official tests ran, {len(failed)} failed, {len(results) - len(ran)} skipped")
sys.exit(1 if failed or len(ran) < EXPECTED_RUNS else 0)
