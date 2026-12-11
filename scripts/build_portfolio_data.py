"""Verify the reviewed synthetic evidence and build the public replay dataset."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import urlsplit

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from assurance.validate_audit import CRITERIA, evaluate, finalize, load

DATA = ROOT / "docs/data"
MANIFEST = ROOT / "scripts/portfolio-evidence.json"
FEEDBACK = "evaluation/synthetic-feedback-cases.json"


def approved_json(path, expected):
    value = load(ROOT / path)
    # Pin the complete parsed content while allowing checkout newline differences.
    encoded = json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8")
    if hashlib.sha256(encoded).hexdigest() != expected:
        raise ValueError(f"Publication review required for changed content: {path}")
    return value


def build():
    approved = load(MANIFEST)
    synthetic = approved_json(FEEDBACK, approved["feedbackDigest"])
    if synthetic["synthetic"] is not True:
        raise ValueError("The feedback fixture must be synthetic")
    inputs = {item["id"]: item["input"] for item in synthetic["cases"]}
    response_schema = load(ROOT / "schemas/output-schema.json")
    report_schema = load(ROOT / "assurance/audit-schema.json")
    for schema in (response_schema, report_schema):
        Draft202012Validator.check_schema(schema)
    response_validator = Draft202012Validator(response_schema, format_checker=FormatChecker())
    report_validator = Draft202012Validator(report_schema)
    policy = (ROOT / "knowledge/municipal-feedback-policy.md").read_text(encoding="utf-8-sig")
    registry = dict(re.findall(r"(?m)^- (S[123]) — .*?: (https?://\S+)\s*$", policy))
    if set(registry) != {"S1", "S2", "S3"}:
        raise ValueError("Invalid source registry")

    cases = []
    for case in load(ROOT / "assurance/audit-test-cases.json")["cases"]:
        case_id = case["id"]
        if case_id not in approved["cases"]:
            continue
        entry = approved["cases"][case_id]
        raw_path = f"assurance/reports/{case_id}-semantic-review.json"
        reviewed_path = entry["reviewed"]
        raw = approved_json(raw_path, entry["rawDigest"])
        reviewed = approved_json(reviewed_path, entry["reviewedDigest"])
        # Both pinned reports name the same approved response and its byte digest.
        actual = evaluate(case, response_validator, registry)
        for report in (raw, reviewed):
            report_validator.validate(report)
            for field in ("case_id", "response_file", "response_sha256", "structural_status",
                          "findings", "structure_score", "status"):
                if report[field] != actual[field]:
                    raise ValueError(f"{case_id}: evidence mismatch in {field}")
        calculated = finalize({**actual, "review": raw["review"]})
        if calculated != reviewed:
            raise ValueError(f"{case_id}: canonical report differs from local finalization")
        scores = {key: raw["review"][key]["score"] for key in CRITERIA}
        scores["structure"] = actual["structure_score"]
        assessed = [score for score in scores.values() if score is not None]
        total, maximum = sum(assessed), 2 * len(assessed)
        if calculated["quality_percent"] is None or round(100 * total / maximum, 2) != calculated["quality_percent"]:
            raise ValueError(f"{case_id}: incomplete or inconsistent criterion scores")
        actual_findings = {(f["code"], f["path"]) for f in actual["findings"]}
        required = {(f["code"], f["path"]) for f in case["expected"]["required_findings"]}
        if (actual["structural_status"] != case["expected"]["structural_status"]
                or not required <= actual_findings
                or calculated["disposition"] != entry["expectedDisposition"]):
            raise ValueError(f"{case_id}: an expected outcome did not match")

        cases.append({
            "id": case_id,
            "feedback": inputs[case["source_test_id"]],
            "response": load(ROOT / actual["response_file"]),
            "structural": actual["structural_status"],
            "findings": [{k: f[k] for k in ("code", "path")} for f in actual["findings"]],
            "review": raw["review"],
            "scores": scores,
            "points": total,
            "maxPoints": maximum,
            "rawQuality": raw["quality_percent"],
            "quality": calculated["quality_percent"],
            "disposition": calculated["disposition"],
            "humanStatus": calculated["status"],
            "source": {"response": actual["response_file"], "raw": raw_path, "reviewed": reviewed_path,
                       "sha256": actual["response_sha256"]},
        })
    if {case["id"] for case in cases} != set(approved["cases"]) or len(cases) != len(approved["cases"]):
        raise ValueError("Publication allowlist and audit case registry disagree")
    return {"cases": cases}


def configure_github():
    result = subprocess.run(["git", "config", "--get", "remote.origin.url"],
                            cwd=ROOT, capture_output=True, text=True, check=False)
    remote = result.stdout.strip()
    if remote.startswith("git@github.com:"):
        remote = "https://github.com/" + remote.removeprefix("git@github.com:")
    if remote.startswith("ssh://git@github.com/"):
        remote = "https://github.com/" + remote.removeprefix("ssh://git@github.com/")
    url = urlsplit(remote)
    if (url.scheme != "https" or url.netloc != "github.com" or url.query or url.fragment
            or not re.fullmatch(r"/[A-Za-z0-9-]+/[A-Za-z0-9_.-]+/?", url.path)):
        raise ValueError("No supported credential-free GitHub origin is configured")
    owner, repo = url.path.strip("/").removesuffix(".git").split("/")
    if repo in ("", ".", ".."):
        raise ValueError("Invalid GitHub repository name")
    suffix = "" if repo.lower() == f"{owner.lower()}.github.io" else f"{repo}/"
    metadata = {"repository": f"https://github.com/{owner}/{repo}",
                "pages": f"https://{owner.lower()}.github.io/{suffix}", "branch": "main"}
    (DATA / "project-metadata.json").write_bytes(json_bytes(metadata))
    print(metadata["pages"])


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--check", action="store_true", help="Verify the committed dataset without writing.")
    mode.add_argument("--configure-github", action="store_true", help="Set public links from the local origin.")
    args = parser.parse_args()
    if args.configure_github:
        configure_github()
        return
    dataset = build()
    output = DATA / "audit-results.json"
    generated = json_bytes(dataset)
    if args.check:
        if output.read_text(encoding="utf-8") != generated.decode("utf-8"):
            raise ValueError("Public dataset is stale. Run scripts/build_portfolio_data.py.")
    else:
        output.write_bytes(generated)
    print(f"Verified {len(dataset['cases'])} reviewed cases and response SHA-256 digests.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        sys.exit(f"Portfolio build failed: {error}")
