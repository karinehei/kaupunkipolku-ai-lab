
from pathlib import Path
import json
import hashlib

ROOT = Path(__file__).resolve().parent

FILES = [
    "knowledge/municipal-feedback-policy.md",
    "knowledge/classification-rules.md",
    "knowledge/privacy-rules.md",
    "schemas/output-schema.json",
]

context_parts = []

print("D03 - Context Integration Test\n")

for filename in FILES:
    path = ROOT / filename
    content = path.read_text(encoding="utf-8")

    assert content.strip(), f"Empty file: {filename}"

    checksum = hashlib.sha256(
        content.encode("utf-8")
    ).hexdigest()

    context_parts.append(
        f"--- BEGIN {filename} ---\n"
        f"{content}\n"
        f"--- END {filename} ---"
    )

    print(f"PASS: {filename}")
    print(f"  Characters: {len(content)}")
    print(f"  SHA256: {checksum}")

context = "\n\n".join(context_parts)

for filename in FILES:
    assert f"--- BEGIN {filename} ---" in context
    assert f"--- END {filename} ---" in context

    original = (ROOT / filename).read_text(
        encoding="utf-8"
    )
    assert original in context

schema = json.loads(
    (ROOT / "schemas/output-schema.json").read_text(
        encoding="utf-8"
    )
)

output_dir = ROOT / "diagnostics"
output_dir.mkdir(exist_ok=True)

output_file = output_dir / "assembled-context.txt"
output_file.write_text(context, encoding="utf-8")

print("\nContext assembly: PASS")
print(f"Included resources: {len(context_parts)}/4")
print(f"Context characters: {len(context)}")
print(f"Required JSON fields: {len(schema['required'])}")
print(f"Context saved to: {output_file}")
print("\nModel execution: NOT_TESTED")
