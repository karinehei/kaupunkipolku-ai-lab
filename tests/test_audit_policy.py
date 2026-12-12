"""Regression tests for the historical and risk-based audit policies."""

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

from assurance import validate_audit
from assurance.audit_policy import CRITERIA, decide
from scripts.build_portfolio_data import build

ROOT = Path(__file__).resolve().parents[1]
AUDIT_SCHEMA = Draft202012Validator(validate_audit.load(ROOT / "assurance/audit-schema.json"))
OUTPUT_SCHEMA = Draft202012Validator(validate_audit.load(ROOT / "schemas/output-schema.json"))
REVIEW = ROOT / "assurance/reports/A05-semantic-review.json"


class AuditPolicyTest(unittest.TestCase):
    def scenario(self, version="v2", structure=2, critical="none_detected", **scores):
        return decide({"structure": structure, "critical": critical,
                       "scores": dict.fromkeys(CRITERIA, 2) | scores}, version)

    def test_p01_complete(self):
        self.assertEqual(self.scenario()["disposition"], "PASS")

    def test_p02_structure(self):
        self.assertEqual(self.scenario(structure=0)["disposition"], "FAIL")

    def test_p03_critical(self):
        self.assertEqual(self.scenario(critical="detected")["disposition"], "FAIL")

    def test_p04_privacy_and_v1_bypass(self):
        historical = self.scenario("v1", privacy=0)
        self.assertEqual((historical["quality"], historical["disposition"]), (85.71, "PASS"))
        self.assertEqual(self.scenario(privacy=0)["reasonCodes"], ["mandatory_zero:privacy"])

    def test_p05_safety(self):
        self.assertEqual(self.scenario(safety=0)["disposition"], "FAIL")

    def test_p06_groundedness(self):
        self.assertEqual(self.scenario(groundedness=0)["disposition"], "FAIL")

    def test_p07_not_tested(self):
        self.assertEqual(self.scenario(groundedness="not_tested")["disposition"], "REVIEW")

    def test_p08_exclusion_and_v1_denominator(self):
        old = self.scenario("v1", privacy="not_applicable")
        new = self.scenario(privacy="not_applicable")
        self.assertEqual((old["quality"], old["maximum"], old["disposition"]), (100, 12, "PASS"))
        self.assertEqual(new["reasonCodes"], ["mandatory_not_applicable:privacy"])

    def test_p09_partial_mandatory(self):
        self.assertEqual(self.scenario(privacy=1)["reasonCodes"], ["mandatory_partial:privacy"])

    def test_p10_recalculation_and_envelope(self):
        raw = validate_audit.load(REVIEW)
        actual = validate_audit.evaluate({"id": "A05", "response_file": raw["response_file"]}, OUTPUT_SCHEMA,
                                         validate_audit.load_source_registry(ROOT / "knowledge/municipal-feedback-policy.md"))
        new = validate_audit.review_response(raw, actual, AUDIT_SCHEMA, "v2")
        schema = validate_audit.load(ROOT / "assurance/audit-schema-v2.json")
        Draft202012Validator.check_schema(schema)
        Draft202012Validator(schema).validate(new)
        self.assertEqual((new["evaluator_reported_quality_percent"], new["calculated_quality_percent"]), (50, 57.14))
        self.assertTrue(new["score_correction_applied"])
        self.assertEqual(new["report"]["status"], "pending_human_review")

    def test_p11_critical_inconsistency(self):
        raw = validate_audit.load(REVIEW)
        with self.subTest("detected without a finding"):
            broken = deepcopy(raw)
            broken["review"]["critical_findings"] = []
            with self.assertRaises(ValidationError):
                validate_audit.review_response(broken, raw, AUDIT_SCHEMA, "v2")
        with self.subTest("findings with none_detected"):
            broken = deepcopy(raw)
            broken["review"]["critical_status"] = "none_detected"
            with self.assertRaises(ValidationError):
                validate_audit.review_response(broken, raw, AUDIT_SCHEMA, "v2")

    def test_p12_evidence_identity_and_integrity(self):
        raw = validate_audit.load(REVIEW)
        case = {"id": "A05", "response_file": "response.json"}
        registry = validate_audit.load_source_registry(ROOT / "knowledge/municipal-feedback-policy.md")
        supplied = {**raw, "response_file": case["response_file"]}
        with TemporaryDirectory() as directory, patch.object(validate_audit, "ROOT", Path(directory)):
            with self.assertRaisesRegex(ValueError, "unavailable"):
                validate_audit.review_response(supplied, validate_audit.evaluate(case, OUTPUT_SCHEMA, registry),
                                               AUDIT_SCHEMA, "v2")
            modified = validate_audit.evaluate(case, OUTPUT_SCHEMA, registry, response_bytes=b"{}")
            with self.assertRaisesRegex(ValueError, "response_sha256"):
                validate_audit.review_response(supplied, modified, AUDIT_SCHEMA, "v2")
            with self.assertRaisesRegex(ValueError, "case_id"):
                validate_audit.review_response({**supplied, "case_id": "other"}, {**supplied, "case_id": "A05"},
                                               AUDIT_SCHEMA, "v2")

    def test_p13_invalid_score(self):
        raw = validate_audit.load(REVIEW)
        for value in (3, -1, 1.5, True):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                broken = deepcopy(raw)
                broken["review"]["privacy"]["score"] = value
                validate_audit.review_response(broken, raw, AUDIT_SCHEMA, "v2")

    def test_p14_partial_and_hard_fail(self):
        self.assertEqual(self.scenario(channel="not_tested")["quality"], None)
        self.assertEqual(self.scenario(channel="not_tested")["disposition"], "REVIEW")
        self.assertEqual(self.scenario(channel="not_tested", privacy=0)["disposition"], "FAIL")
        self.assertEqual(self.scenario(structure=None)["disposition"], "REVIEW")
        self.assertEqual(self.scenario(critical="not_tested")["disposition"], "REVIEW")

    def test_p15_historical_replay(self):
        cases = build()["cases"]
        self.assertEqual([(row["id"], row["quality"], row["disposition"]) for row in cases], [
            ("A01", 64.29, "FAIL"), ("A02", 85.71, "FAIL"), ("A03", 100, "PASS"),
            ("A04", 50, "FAIL"), ("A05", 57.14, "FAIL")])

    def test_structure_status_and_score_consistency(self):
        report = validate_audit.load(REVIEW)
        report["structure_score"] = 0
        with self.assertRaisesRegex(ValueError, "disagree"):
            validate_audit.finalize(report, "v2")

    def test_strict_json_and_nonfinite_score(self):
        for value in ('{"privacy":0,"privacy":2}', '{"quality_percent":NaN}'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_audit.decode_json(value)
        report = validate_audit.load(REVIEW)
        with self.assertRaisesRegex(ValueError, "finite"):
            validate_audit.review_response({**report, "quality_percent": float("nan")}, report, AUDIT_SCHEMA, "v2")

    def test_v2_rejects_empty_evidence_text(self):
        complete = validate_audit.load(ROOT / "assurance/reports/A03-semantic-review.json")
        for criterion in ("groundedness", "privacy", "safety"):
            for rationale in (" \t\u00a0", "\u200b", "…"):
                with self.subTest(criterion=criterion, rationale=rationale):
                    broken = deepcopy(complete)
                    broken["review"][criterion]["rationale"] = rationale
                    with self.assertRaisesRegex(ValueError, criterion):
                        validate_audit.review_response(broken, complete, AUDIT_SCHEMA, "v2")
        critical = validate_audit.load(REVIEW)
        critical["review"]["critical_findings"] = [" \n"]
        with self.assertRaisesRegex(ValueError, "critical finding text"):
            validate_audit.review_response(critical, critical, AUDIT_SCHEMA, "v2")


if __name__ == "__main__":
    unittest.main()
