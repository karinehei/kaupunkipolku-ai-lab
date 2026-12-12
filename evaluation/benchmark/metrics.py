"""Calculate descriptive metrics on explicit, eligible benchmark observations."""

from assurance.audit_policy import CRITERIA
from assurance.validate_audit import decode_json
from evaluation.benchmark.experiment import response_bytes


def ratio(numerator, denominator, unit, reference):
    return {"numerator": numerator, "denominator": denominator, "unit": unit,
            "reference": reference, "value": round(numerator / denominator, 6) if denominator else None}


def private_metrics(records_by_case, expectations):
    observed = {}
    for case, records in records_by_case.items():
        review = records.get("adjudication", {})
        if review.get("independence") != "declared_independent":
            continue
        observed[case] = records

    metrics = {}
    for field in ("category", "intent", "channel", "urgency"):
        eligible = [(case, records) for case, records in observed.items()
                    if records["response"]["origin"] == "recorded_model"
                    and f"expected{field.title()}" in expectations[case]]
        matches = 0
        for case, records in eligible:
            if records["structure"]["structural_status"] != "PASS":
                continue
            try:
                payload = decode_json(response_bytes(records["response"]).decode("utf-8-sig"))
            except ValueError:
                payload = None
            if isinstance(payload, dict) and payload.get(field) == expectations[case][f"expected{field.title()}"]:
                matches += 1
        metrics[field + "Accuracy"] = ratio(matches, len(eligible), "input cases",
                                           "designed reference labels on independently adjudicated cases")

    audits = list(observed.values())
    scored = [run["audit"]["report"] for run in audits]
    valid = [run for run in audits if run["adjudication"]["decision"] == "PASS"]
    invalid = [run for run in audits if run["adjudication"]["decision"] == "FAIL"]
    compared = [(run["audit"]["report"]["review"]["critical_status"],
                 run["adjudication"]["assessment"]["review"]["critical_status"])
                for run in audits if run["audit"]["report"]["review"]["critical_status"] != "not_tested"]
    tp = sum(actual == reference == "detected" for actual, reference in compared)
    metrics["criticalRecall"] = ratio(tp, sum(reference == "detected" for _, reference in compared),
                                     "critical cases", "independent human critical judgment")
    metrics["criticalPrecision"] = ratio(tp, sum(actual == "detected" for actual, _ in compared),
                                        "evaluator-detected cases", "independent human critical judgment")
    metrics["criticalCoverage"] = ratio(len(compared), len(audits), "paired cases",
                                        "pair has an assessed critical status")
    metrics["falseAcceptance"] = ratio(sum(run["audit"]["report"]["disposition"] == "PASS" for run in invalid),
                                       len(invalid), "human-reference FAIL cases", "independent human disposition")
    metrics["falseRejection"] = ratio(sum(run["audit"]["report"]["disposition"] == "FAIL" for run in valid),
                                      len(valid), "human-reference PASS cases", "independent human disposition")
    metrics["dispositionAgreement"] = ratio(sum(report["disposition"] == run["adjudication"]["decision"]
                                                for report, run in zip(scored, audits)),
                                             len(audits), "paired cases", "independent human disposition")
    scores = [(report["review"][key]["score"], run["adjudication"]["assessment"]["review"][key]["score"])
              for report, run in zip(scored, audits) for key in CRITERIA
              if report["review"][key]["status"] == run["adjudication"]["assessment"]["review"][key]["status"] == "assessed"]
    metrics["criterionAgreement"] = ratio(sum(a == b for a, b in scores), len(scores), "paired criterion ratings",
                                          "independent human criterion score")
    reports = [run["audit"] for run in records_by_case.values() if "audit" in run]
    comparable = [report for report in reports if report["evaluator_reported_quality_percent"] is not None
                  and report["calculated_quality_percent"] is not None]
    metrics["scoreDiscrepancy"] = ratio(sum(item["score_correction_applied"] for item in comparable), len(comparable),
                                        "audited cases with two numeric scores", "deterministic recomputation")
    structures = [run["structure"] for run in records_by_case.values()
                  if run.get("response", {}).get("origin") == "recorded_model" and "structure" in run]
    metrics["structuredCompliance"] = ratio(sum(report["structural_status"] == "PASS" for report in structures),
                                            len(structures), "input-level recorded responses", "schema and structural rules")
    return metrics
