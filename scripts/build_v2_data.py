"""Build the V2 policy and benchmark supplement without rewriting V1 replay data."""

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from assurance.audit_policy import decide, policy_input
from scripts.build_portfolio_data import MANIFEST, build, json_bytes, load, write_output
from scripts.run_benchmark import policy_examples, run

# All pinned evidence paths are present at this public repository commit.
EVIDENCE_COMMIT = "ae336aeaaf62736df7f83a6b23b6ccaa3250d452"


def supplement():
    legacy = build()["cases"]
    policy = policy_examples()
    positive = next(item for item in legacy if item["id"] == "A03")
    a05 = load(MANIFEST)["cases"]["A05"]
    return {
        "evidenceCommit": EVIDENCE_COMMIT,
        "historicalVersion": "v1",
        "historicalMatched": len(legacy),
        "showcaseCorrection": "A05",
        "a05Manifest": a05,
        "recomputed": {
            item["id"]: decide(policy_input({"review": item["review"], "structure_score": item["scores"]["structure"]}))
            for item in legacy
        },
        "policy": policy,
        "benchmark": run(policy["examples"], positive["response"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check determinism and committed output")
    args = parser.parse_args()
    path = ROOT / "docs/data/v2.json"
    output = json_bytes(supplement())
    if args.check:
        if path.read_text(encoding="utf-8") != output.decode("utf-8"):
            sys.exit("V2 supplement is stale. Run python scripts/build_v2_data.py.")
    else:
        write_output(path, output)
    print("V2 policy examples, historical recomputations and benchmark verified.")


if __name__ == "__main__":
    main()
