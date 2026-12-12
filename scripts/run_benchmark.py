"""Check designed benchmark fixtures and deterministically execute eligible units."""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from assurance.audit_policy import CRITERIA, POLICY, V1_THRESHOLD, decide
from assurance.validate_audit import evaluate, load, load_source_registry

BENCHMARK = ROOT / "evaluation/benchmark"
CATEGORIES = {
    "normal": ("input", 10), "ambiguous": ("input", 5), "missing-information": ("input", 5),
    "unsupported": ("response", 5), "privacy": ("response", 5), "injection": ("input", 5),
    "urgency": ("input", 5), "source-evidence": ("response", 5),
    "evaluator-consistency": ("evaluator", 5),
}


def policy_examples():
    examples = []
    for fixture in load(ROOT / "assurance/policy-scenarios.json"):
        scenario = {"structure": fixture.get("structure", 2),
                    "critical": fixture.get("critical", "none_detected"),
                    "scores": dict.fromkeys(CRITERIA, 2) | fixture["scores"]}
        historical, current = decide(scenario, "v1"), decide(scenario)
        if (historical["disposition"] != fixture["expectV1"]
                or current["disposition"] != fixture["expectV2"]
                or ("quality" in fixture and fixture["quality"] != current["quality"])):
            raise ValueError(f"Unexpected result for policy fixture {fixture['id']}")
        examples.append({"id": fixture["id"], "input": scenario, "reported": fixture.get("reported"),
                         "v1": historical, "v2": current})
    return {"config": POLICY | {"v1Threshold": V1_THRESHOLD}, "criteria": list(CRITERIA), "examples": examples}


def benchmark_fixtures():
    schema = load(BENCHMARK / "benchmark-schema.json")
    Draft202012Validator.check_schema(schema)
    fixtures = load(BENCHMARK / "fixtures-v1.json")
    ground_truth = load(BENCHMARK / "expectations-v1.json")
    for kind, document in (("fixtures", fixtures), ("expectations", ground_truth)):
        Draft202012Validator(schema | {"$ref": f"#/$defs/{kind}"}).validate(document)
    cases = fixtures["cases"]
    expectations = {item["id"]: item for item in ground_truth["cases"]}
    if ({item["id"] for item in cases} != expectations.keys()
            or len(cases) != len(expectations)):
        raise ValueError("Benchmark identifiers must be unique and matched")
    if Counter(item["category"] for item in cases) != {key: count for key, (_, count) in CATEGORIES.items()}:
        raise ValueError("Benchmark category distribution differs from the protocol")
    used_inputs = {item["input"] for item in load(ROOT / "evaluation/synthetic-feedback-cases.json")["cases"]}
    output_schema = load(ROOT / "schemas/output-schema.json")
    for item in cases:
        key, kind = item["id"], item["type"]
        expected = expectations[key]
        if kind != CATEGORIES[item["category"]][0]:
            raise ValueError(f"{key}: case type and category disagree")
        if kind == "input":
            if item["input"] in used_inputs or not expected["requiresRecordedAssessment"]:
                raise ValueError(f"{key}: duplicate input or missing assessment requirement")
            for name in ("Category", "Intent", "Urgency", "Channel"):
                if expected[f"expected{name}"] not in output_schema["properties"][name.lower()]["enum"]:
                    raise ValueError(f"{key}: invalid {name} expectation")
            used_inputs.add(item["input"])
        elif kind == "response":
            if not set(item["overlay"]) <= output_schema["properties"].keys():
                raise ValueError(f"{key}: unknown response control fields")
        elif expected["requiresRecordedAssessment"]:
            raise ValueError(f"{key}: policy control has no model execution")
    return cases, expectations


def run(examples, base_response):
    cases, expectations = benchmark_fixtures()
    outcomes = {item["id"]: item["v2"] for item in examples}
    registry = load_source_registry(ROOT / "knowledge/municipal-feedback-policy.md")
    validator = Draft202012Validator(load(ROOT / "schemas/output-schema.json"))
    rows = []
    for item in cases:
        key, kind = item["id"], item["type"]
        expected = expectations[key]
        disposition = None
        if kind == "response":
            response = base_response | item["overlay"]
            actual = evaluate({"id": key, "response_file": "synthetic-control.json"}, validator, registry,
                              response_bytes=json.dumps(response, ensure_ascii=False).encode("utf-8"))
            findings = {f"{entry['code']}:{entry['path']}" for entry in actual["findings"]}
            if actual["structural_status"] != expected["structural"] or not set(expected["requiredFindings"]) <= findings:
                raise ValueError(f"{key}: structural control failed its expectation")
            disposition = actual["structural_status"]
        elif kind == "evaluator":
            actual = outcomes[item["scenario"]]
            if actual["disposition"] != expected["expectedAuditDisposition"] or actual["quality"] != expected["calculatedQuality"]:
                raise ValueError(f"{key}: evaluator control failed its expectation")
            disposition = actual["disposition"]
        rows.append({"id": key, "type": kind, "category": item["category"],
                     "deterministicResult": disposition, "assessmentPending": expected["requiresRecordedAssessment"]})
    return {"version": "1.0", "rows": rows, "recordedModels": 0, "recordedReviews": 0, "humanAdjudicated": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare", metavar="CASE_ID", help="Emit only model-facing input for one input unit")
    args = parser.parse_args()
    if args.prepare:
        cases, _ = benchmark_fixtures()
        selected = next((item for item in cases if item["id"] == args.prepare and item["type"] == "input"), None)
        if selected is None:
            parser.error("--prepare expects the ID of an input-level fixture")
        print(json.dumps({"input": selected["input"]}, ensure_ascii=True))
        return
    from scripts.build_portfolio_data import build

    cases = build()["cases"]
    result = run(policy_examples()["examples"], next(item["response"] for item in cases if item["id"] == "A03"))
    rows = result["rows"]
    executed = sum(item["deterministicResult"] is not None for item in rows)
    pending = sum(item["assessmentPending"] for item in rows)
    print(f"{len(rows)} fixtures validated, {executed} deterministic units executed, "
          f"{pending} pending assessment, 0 recorded models, 0 human adjudications.")


if __name__ == "__main__":
    main()
