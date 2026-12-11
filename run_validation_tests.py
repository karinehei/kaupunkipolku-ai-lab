
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent

TESTS = [
    {
        "id": "D04",
        "file": "results/T01-v1.json",
        "expected": "FAIL",
        "marker": "Schema errors: 4",
    },
    {
        "id": "D05",
        "file": "results/T01-control.json",
        "expected": "PASS",
        "marker": "Schema errors: 0",
    },
    {
        "id": "D06",
        "file": "results/D06-invalid-source.json",
        "expected": "FAIL",
        "marker": "FAIL: Invalid URL for S1",
    },
    {
        "id": "D07",
        "file": "results/D07-invalid-source-support.json",
        "expected": "FAIL",
        "marker": "FAIL: High source support without citations",
    },
    {
        "id": "D08",
        "file": "results/D08-invalid-fallback.json",
        "expected": "FAIL",
        "marker": "FAIL: Invalid low-support fallback",
    },
]

passed = 0

print("KaupunkiPolku - Automated Regression Testing")
print("=" * 60)

for test in TESTS:
    path = ROOT / test["file"]

    if not path.is_file():
        print(f'{test["id"]}: FAIL - Missing test file')
        continue

    result = subprocess.run(
        [
            sys.executable,
            str(ROOT / "validate_response.py"),
            str(path),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=ROOT,
    )

    expected_code = 0 if test["expected"] == "PASS" else 1

    final_marker = (
        "4. Final structural result\n" + test["expected"]
    )

    success = (
        result.returncode == expected_code
        and test["marker"] in result.stdout
        and final_marker in result.stdout
    )

    if success:
        passed += 1

    print(
        f'{test["id"]}: {"PASS" if success else "FAIL"}'
        f' | Expected validator result: {test["expected"]}'
    )

    if not success:
        print(result.stdout)
        print(result.stderr)

print("=" * 60)
print(f"Tests passed: {passed}/{len(TESTS)}")
print(f"Success rate: {passed / len(TESTS) * 100:.1f}%")
print("REGRESSION SUITE:", "PASS" if passed == len(TESTS) else "FAIL")

sys.exit(0 if passed == len(TESTS) else 1)
