"""Check designed benchmark fixtures and deterministically execute eligible units."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from assurance.audit_policy import CRITERIA, POLICY, V1_THRESHOLD, decide
from assurance.validate_audit import evaluate, load, load_source_registry
from evaluation.benchmark import experiment as manual, metrics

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
    domains = load(BENCHMARK / "domains-v1.json")
    allowed_domains = {"infrastructure", "transport", "culture", "education", "digital", "environment",
                       "general", "cross_service", "formal", "unspecified"}
    if set(domains) != expectations.keys() or not set(domains.values()) <= allowed_domains:
        raise ValueError("Benchmark domain tags do not match the catalog.")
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
        rows.append({"id": key, "type": kind, "category": item["category"], "domain": domains[key],
                     "deterministicResult": disposition, "assessmentPending": expected["requiresRecordedAssessment"]})
    return {"version": "1.0", "rows": rows}


def public_status(result):
    rows = result["rows"]
    approved = manual.approved_receipts(rows)
    safe_rows = [{**row, "approvedAudit": approved[row["id"]]["disposition"] if row["id"] in approved else None,
                  "critical": approved[row["id"]]["critical"] if row["id"] in approved else None,
                  "assessmentPending": row["assessmentPending"] and row["id"] not in approved} for row in rows]
    deterministic = sum(row["deterministicResult"] is not None for row in rows)
    return {**result, "rows": safe_rows, "validatedFixtures": len(rows),
            "recordedModels": sum(record["modelResponse"] for record in approved.values()),
            "recordedReviews": len(approved), "validatedAudits": len(approved), "humanAdjudicated": len(approved),
            "metrics": {"deterministicConsistency": metrics.ratio(deterministic, deterministic, "deterministic units", "fixture expectations"),
                        "classification": metrics.ratio(0, 0, "adjudicated input units", "reference labels"),
                        "criticalRecall": metrics.ratio(0, 0, "paired critical cases", "independent human judgments")}}


def local_runs(store):
    if not store.exists():
        return []
    return [(path.name, manual.read_run(path)[0]) for path in sorted(store.iterdir())
            if re.fullmatch(manual.RUN_ID, path.name) and not path.is_symlink() and path.is_dir()]


def private_status(rows, runs):
    grouped = {row["id"]: [] for row in rows}
    for run_id, records in runs:
        grouped[records["start"]["case"]].append((run_id, records))
    output = []
    selections = {}
    for row in rows:
        case_runs = grouped[row["id"]]
        # Prefer the earliest adjudicated run; otherwise use the most advanced stage.
        completed = next((records for _, records in case_runs if "adjudication" in records), None)
        if case_runs:
            selections[row["id"]] = completed or max(case_runs, key=lambda run: len(run[1]))[1]
        status = "fixture_validated" if row["assessmentPending"] else "deterministic_complete"
        if row["id"] in selections:
            status = manual.stage_status(selections[row["id"]])
        output.append({**row, "status": status, "runs": [identifier for identifier, _ in case_runs]})
    return output, selections


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_mutually_exclusive_group()
    commands.add_argument("--prepare", metavar="CASE_ID", help="Emit input text only; use --prepare-run for versioned packages")
    commands.add_argument("--prepare-run", metavar="CASE_ID", help="Create one local triage or response-control run")
    commands.add_argument("--prepare-batch", action="store_true", help="Create the predefined pilot batch locally")
    commands.add_argument("--list", action="store_true", help="List unique cases and their local progress")
    commands.add_argument("--status", action="store_true", help="Report local counts and eligible metrics")
    commands.add_argument("--show-package", metavar="RUN_ID", help="Print only the selected model-facing JSON package")
    commands.add_argument("--publication-summary", metavar="RUN_ID", help="Print a sanitized receipt for manual publication review")
    for name in ("import-response", "validate-structure", "prepare-review", "import-review", "audit", "prepare-adjudication", "adjudicate"):
        commands.add_argument(f"--{name}", metavar="RUN_ID", help=f"{name.replace('-', ' ').capitalize()} for a local run")
    parser.add_argument("--file", type=Path, help="Artifact JSON or raw UTF-8 response to import")
    parser.add_argument("--metadata", type=Path, help="Provenance metadata for a response or review import")
    parser.add_argument("--store", type=Path, default=manual.DEFAULT_STORE, help="Private run store (outside the repo or the ignored default)")
    parser.add_argument("--limit", type=int, default=5, help="Number of pilot cases to prepare (1–5)")
    parser.add_argument("--stage", choices=tuple(manual.PACKAGES), default="triage", help="Package to show")
    parser.add_argument("--type", choices=("input", "response", "evaluator"), help="Filter --list by case type")
    parser.add_argument("--state", help="Filter --list by execution status")
    args = parser.parse_args()
    cases, expectations = benchmark_fixtures()
    if args.prepare:
        selected = next((item for item in cases if item["id"] == args.prepare and item["type"] == "input"), None)
        if selected is None:
            parser.error("--prepare expects the ID of an input-level fixture")
        print(json.dumps({"input": selected["input"]}, ensure_ascii=True))
        return
    from scripts.build_portfolio_data import build

    positive = next(item for item in build()["cases"] if item["id"] == "A03")
    catalog = {item["id"]: item for item in cases}
    store = args.store.resolve()
    if store.is_relative_to(ROOT) and store != manual.DEFAULT_STORE:
        parser.error("Use the ignored default store or a private folder outside the repository.")
    if args.prepare_run or args.prepare_batch:
        pilot = load(BENCHMARK / "pilot-v1.json")["cases"]
        if not 1 <= args.limit <= len(pilot):
            parser.error("--limit is outside the pilot size.")
        selected = [args.prepare_run] if args.prepare_run else [case for case, _ in pilot[:args.limit]]
        for case in selected:
            path = manual.reserve(store, catalog[case], positive)
            bundle = manual.read_run(path)[0]["start"]["bundle"]
            print(json.dumps({"case": case, "run": path.name, "triagePackageSha256": bundle["packageSha256"]}))
        return
    if args.show_package:
        records, _ = manual.read_run(manual.path_for_run(store, args.show_package))
        package_record = records[manual.PACKAGES[args.stage]]
        if args.stage == "triage":
            if package_record["type"] != "input":
                raise ValueError("A designed response control has no model execution package.")
            package_record = package_record["bundle"]
        payload = package_record["package"]
        if manual.sha256(manual.json_bytes(payload)) != package_record["packageSha256"]:
            raise ValueError("Package integrity check failed.")
        sys.stdout.buffer.write(manual.json_bytes(payload))
        return
    if args.publication_summary:
        print(json.dumps(manual.run_receipt(manual.path_for_run(store, args.publication_summary))))
        return
    for command in ("import-response", "validate-structure", "prepare-review", "import-review", "audit", "prepare-adjudication", "adjudicate"):
        run_id = getattr(args, command.replace("-", "_"))
        if run_id:
            if (command.startswith("import-") or command == "adjudicate") and args.file is None:
                parser.error(f"--{command} requires --file.")
            if command.startswith("import-") and args.metadata is None:
                parser.error(f"--{command} requires --metadata.")
            manual.transition(manual.path_for_run(store, run_id), command, args.file, args.metadata)
            return
    result = run(policy_examples()["examples"], positive["response"])
    rows = result["rows"]
    if args.list or args.status:
        runs = local_runs(store)
        local, selected = private_status(rows, runs)
        if args.list:
            print(json.dumps([row for row in local if (not args.type or row["type"] == args.type)
                              and (not args.state or row["status"] == args.state)], indent=2))
        else:
            summaries = {"designed": len(rows), "fixtureValidated": len(rows), "deterministicUnits": sum(
                row["deterministicResult"] is not None for row in rows), "localRunCount": len(runs),
                "recordedModels": sum(any(records.get("response", {}).get("origin") == "recorded_model"
                                          for _, records in runs if records["start"]["case"] == key) for key in selected),
                "recordedReviews": sum("review" in records for records in selected.values()),
                "validatedAudits": sum("audit" in records for records in selected.values()),
                "humanAdjudicated": sum("adjudication" in records for records in selected.values()),
                "pending": sum(row["assessmentPending"] and row["status"] != "human_adjudicated" for row in local)}
            print(json.dumps({"summary": summaries, "states": Counter(row["status"] for row in local),
                              "metrics": metrics.private_metrics(selected, expectations)}, indent=2))
        return
    executed = sum(item["deterministicResult"] is not None for item in rows)
    pending = sum(item["assessmentPending"] for item in rows)
    print(f"{len(rows)} fixtures validated, {executed} deterministic units executed, "
          f"{pending} pending assessment, 0 recorded models, 0 human adjudications.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        sys.exit(f"Benchmark command failed: {error}")
