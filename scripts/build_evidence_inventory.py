"""Generate and validate the curated evidence inventory and report index."""

import argparse
from pathlib import Path
import re
import sys

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.build_portfolio_data import MANIFEST, build, json_bytes, load, write_output

EVIDENCE_COMMIT = "ae336aeaaf62736df7f83a6b23b6ccaa3250d452"
INVENTORY = ROOT / "evidence/evidence-inventory.json"


def record(identifier, module, kind, description, status, provenance, method, limitations,
           path=None, commit=None, digest=None, scope=None):
    return {"evidence_id": identifier, "module": module, "evidence_type": kind, "description": description,
            "relative_path": path, "source_commit": commit, "sha256": digest, "digest_scope": scope,
            **dict.fromkeys(("model_provider", "model_identifier", "model_version", "execution_date",
                             "execution_environment", "prompt_version", "knowledge_version", "independence")),
            "verification_status": status, "provenance_status": provenance, "verification_method": method,
            "publication_status": "approved" if path else "unavailable", "limitations": limitations}


def inventory(cases):
    manifest = load(MANIFEST)["cases"]
    records = [
        record("COPILOT-CONCEPT", "copilot", "design", "Documented municipal guidance concept.",
               "conceptual", "conceptual", "Repository documentation review.",
               "No configuration export, executed trial, or runtime transcript.", "README.md"),
        record("COPILOT-RUNTIME", "copilot", "runtime_evidence", "Provider-side runtime evidence.",
               "unavailable", "unavailable", "Current tree and Git path history reviewed.",
               "Agent configuration, knowledge configuration, and raw executions are missing."),
    ]
    for module in ("copilot", "gemini", "assurance"):
        records.append(record(f"{module.upper()}-REPORT", module, "original_report", "Original module implementation report.",
                              "unavailable", "unavailable", "Current tree and Git path history reviewed.",
                              "A repository-based summary is available. The original report has not been supplied."))
    for item in cases:
        key, sources = item["id"], item["source"]
        control = key in ("A04", "A05")
        records.extend([
            record(f"{key}-RESPONSE", "assurance" if control else "gemini", "synthetic_control" if control else "response",
                   "Designed response control." if control else "Archived response used in the audit.",
                   "verified", "verified" if control else "recorded_unverified",
                   "Original bytes matched SHA-256 from the historical audit.",
                   "Deliberately modified fixture; no model execution claimed." if control else
                   "Repository module association is descriptive. Provider and exact model were not evidenced.",
                   sources["response"], EVIDENCE_COMMIT, sources["sha256"], "raw_bytes"),
            record(f"{key}-ASSESSMENT", "assurance", "raw_assessment", "Archived semantic assessment.",
                   "verified", "recorded_unverified", "Matched the publication manifest's canonical JSON digest.",
                   "Provider, execution date, prompt, knowledge bundle, independence and original provider export are unavailable.",
                   sources["raw"], EVIDENCE_COMMIT, manifest[key]["rawDigest"], "canonical_json"),
            record(f"{key}-CANONICAL", "assurance", "canonical_review", "Canonical historical V1 audit.",
                   "verified", "verified", "V1 recomputed the stored structure, aggregate and disposition.",
                   "No independent human adjudication is evidenced. V1 reproduction does not establish semantic accuracy.",
                   sources["reviewed"], EVIDENCE_COMMIT, manifest[key]["reviewedDigest"], "canonical_json"),
        ])
    value = {"version": "1.0", "records": records}
    schema = load(ROOT / "evidence/evidence-inventory.schema.json")
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(value)
    if len({item["evidence_id"] for item in records}) != len(records):
        raise ValueError("Duplicate evidence ID")
    for item in records:
        if item["relative_path"]:
            path = (ROOT / item["relative_path"]).resolve()
            if not path.is_relative_to(ROOT) or not path.is_file():
                raise ValueError(f"Bad evidence path for {item['evidence_id']}")
    return value


def report_index():
    base = ROOT / "docs/reports"
    data = load(base / "index.json")
    if data["version"] != "1.0" or [item["id"] for item in data["reports"]] != ["copilot", "gemini", "assurance"]:
        raise ValueError("Technical report index is incomplete")
    html = (base / "index.html").read_text(encoding="utf-8")
    for item in data["reports"]:
        key = item["id"]
        if (item != {"id": key, "originalStatus": "unavailable", "summary": f"./reports/index.html#{key}",
                     "coverage": f"{key}Coverage"}
                or not re.search(f'id="{key}"', html)):
            raise ValueError(f"Invalid report availability or destination for {key}")
    return data["reports"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    output = json_bytes(inventory(build()["cases"]))
    report_index()
    if args.check:
        if INVENTORY.read_text(encoding="utf-8") != output.decode("utf-8"):
            sys.exit("Evidence inventory is stale. Run python scripts/build_evidence_inventory.py.")
    else:
        write_output(INVENTORY, output)
    print("Evidence inventory and technical report availability verified.")


if __name__ == "__main__":
    main()
