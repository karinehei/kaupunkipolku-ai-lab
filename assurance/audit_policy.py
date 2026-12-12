"""Policy reduction over schema-validated evaluations, or hypothetical scores."""

import json
from pathlib import Path

CRITERIA = ("classification", "channel", "groundedness", "uncertainty", "privacy", "safety")
V1_THRESHOLD = 85
POLICY = json.loads((Path(__file__).parent / "policies/audit-policy-v2.json").read_text(encoding="utf-8"))


def policy_input(report):
    review = report["review"]
    return {
        "structure": report["structure_score"],
        "critical": review["critical_status"],
        "scores": {name: review[name]["score"] if review[name]["status"] == "assessed"
                   else review[name]["status"] for name in CRITERIA},
    }


def decide(scenario, version="v2"):
    structure = scenario["structure"]
    critical = scenario["critical"]
    scores = scenario["scores"]
    values = [scores[name] for name in CRITERIA]
    if version not in ("v1", POLICY["version"]):
        raise ValueError(f"Unknown policy version: {version}")
    if (isinstance(structure, bool) or structure not in (0, 2, None)
            or critical not in ("not_tested", "detected", "none_detected")
            or any(isinstance(value, bool) or value not in (0, 1, 2, "not_tested", "not_applicable") for value in values)):
        raise ValueError("Invalid policy input")

    complete = structure is not None and critical != "not_tested" and "not_tested" not in values
    assessed = [score for score in [*values, structure] if isinstance(score, (int, float))]
    points, maximum = sum(assessed), 2 * len(assessed)
    percentage = round(100 * points / maximum, 2) if complete else None
    # Compare exact points, rather than a rounded percentage, to the threshold.
    threshold = V1_THRESHOLD if version == "v1" else POLICY["threshold"]
    mandatory = POLICY["mandatory"] if version == POLICY["version"] else ()
    zeros = [f"mandatory_zero:{name}" for name in mandatory if scores[name] == 0]
    hard_failures = (["structure_failed"] if structure == 0 else [])
    hard_failures += ["critical_detected"] if critical == "detected" else []
    hard_failures += zeros

    blockers = (["evaluation_incomplete"] if not complete else [])
    blockers += [f"mandatory_not_applicable:{name}" for name in mandatory
                 if scores[name] == "not_applicable"]
    blockers += [f"mandatory_partial:{name}" for name in mandatory
                 if isinstance(scores[name], (int, float)) and 0 < scores[name] < POLICY["mandatoryMinimum"]]
    if complete and 100 * points < threshold * maximum:
        blockers.append("below_threshold")

    disposition, reasons = ("FAIL", hard_failures) if hard_failures else (
        ("REVIEW", blockers) if blockers else ("PASS", ["criteria_met"]))
    return {"quality": percentage, "points": points, "maximum": maximum,
            "disposition": disposition, "reasonCodes": reasons}
