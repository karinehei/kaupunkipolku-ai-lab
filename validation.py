
from pathlib import Path
import json
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent

files = [
    "knowledge/municipal-feedback-policy.md",
    "knowledge/classification-rules.md",
    "knowledge/privacy-rules.md",
    "schemas/output-schema.json",
]

contents = {}

for filename in files:
    path = ROOT / filename

    try:
        content = path.read_text(encoding="utf-8")
        if not content.strip():
            raise ValueError("Empty file")

        contents[filename] = content
        print(f"PASS: {filename} ({len(content)} characters)")

    except (OSError, UnicodeError, ValueError) as error:
        print(f"FAIL: {filename}: {error}")

print(f"\nAvailable files: {len(contents)}/{len(files)}")

schema_path = "schemas/output-schema.json"

if schema_path in contents:
    schema = json.loads(contents[schema_path])
    Draft202012Validator.check_schema(schema)

    print("\nJSON Schema: VALID")
    print("Required fields:", len(schema["required"]))

    for field in [
        "category",
        "intent",
        "urgency",
        "privacy_risk",
        "channel",
    ]:
        values = schema["properties"][field].get("enum", [])
        print(f"{field}: {values}")
