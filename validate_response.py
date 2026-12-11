
from pathlib import Path
import json
import sys
import re
from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parent

schema = json.loads(
    (ROOT / "schemas/output-schema.json")
    .read_text(encoding="utf-8")
)

policy = (
    ROOT / "knowledge/municipal-feedback-policy.md"
).read_text(encoding="utf-8")

source_registry = dict(
    re.findall(
        r"(?m)^- (S[123]) — .*?: (https?://\S+)$",
        policy
    )
)

if set(source_registry) != {"S1", "S2", "S3"}:
    raise ValueError("Invalid source registry")

Draft202012Validator.check_schema(schema)

if len(sys.argv) != 2:
    sys.exit("Usage: python validate_response.py results/T01-v1.json")

response_path = Path(sys.argv[1])

response = json.loads(
    response_path.read_text(encoding="utf-8")
)

validator = Draft202012Validator(
    schema,
    format_checker=FormatChecker()
)

errors = sorted(
    validator.iter_errors(response),
    key=lambda e: str(list(e.absolute_path))
)

print("D04 - External Output Validation")
print(f"Response: {response_path.name}\n")

print("1. JSON Schema validation")

for error in errors:
    field = ".".join(map(str, error.absolute_path))
    print(f"FAIL: {field or 'root'}")
    print(f"  {error.message}")

print(f"Schema errors: {len(errors)}")

print("\n2. Source registry validation")

source_errors = []

if not errors:
    for source in response["sources"]:
        source_id = source["id"]
        expected_url = source_registry.get(source_id)

        if source["url"] != expected_url:
            source_errors.append(source_id)
            print(f"FAIL: Invalid URL for {source_id}")
        else:
            print(f"PASS: {source_id}")

    if not response["sources"]:
        print("No source citations provided")

    print("\n3. Cross-field validation")

    if (
        response["source_support"] == "high"
        and not response["sources"]
    ):
        source_errors.append("missing_evidence")
        print("FAIL: High source support without citations")

    if (
        response["source_support"] == "low"
        and response["channel"] not in [
            "manual_review",
            "emergency_services"
        ]
    ):
        source_errors.append("invalid_fallback")
        print("FAIL: Invalid low-support fallback")
else:
    print("SKIPPED: Response failed schema validation")

print("\n4. Final structural result")

passed = not errors and not source_errors

print("PASS" if passed else "FAIL")
print("Semantic evaluation: NOT_TESTED")
print("Human approval: REQUIRED")

sys.exit(0 if passed else 1)
