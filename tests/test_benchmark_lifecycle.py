from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from assurance.audit_policy import CRITERIA
from assurance.validate_audit import load
from evaluation.benchmark import experiment as manual, metrics
from scripts.build_evidence_inventory import inventory, report_index
from scripts.build_portfolio_data import build
from scripts.run_benchmark import benchmark_fixtures, policy_examples, private_status, public_status, run


class BenchmarkLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.legacy = build()["cases"]
        cls.base = next(case for case in cls.legacy if case["id"] == "A03")
        cases, cls.expectations = benchmark_fixtures()
        cls.cases = {case["id"]: case for case in cases}
        cls.baseline = run(policy_examples()["examples"], cls.base["response"])

    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.store = Path(directory.name)

    def json_file(self, name, data):
        file = self.store / name
        file.write_bytes(manual.json_bytes(data))
        return file

    def provenance(self, name, bundle, *, review=False):
        data = dict.fromkeys(("provider", "modelIdentifier", "modelVersion", "executionUtc", "environment"))
        data["packageSha256"] = bundle["packageSha256"]
        if review:
            data["independence"] = "declared_independent"
        return self.json_file(name, data)

    def assessment(self):
        return {"review": {**{criterion: {"status": "assessed", "score": 2, "rationale": "Synthetic regression evidence."}
                              for criterion in CRITERIA}, "critical_status": "none_detected", "critical_findings": []},
                "quality_percent": 100}

    def prepare_input(self):
        path = manual.reserve(self.store, self.cases["B01"], self.base)
        captured = manual.read_run(path)[0]["start"]["bundle"]
        raw = manual.json_bytes(self.base["response"]).replace(b"\n", b"\r\n")
        file = self.store / "response.json"
        file.write_bytes(raw)
        manual.transition(path, "import-response", file, self.provenance("model.json", captured))
        return path, raw

    def test_complete_run_and_blind_packages(self):
        path, raw = self.prepare_input()
        with self.assertRaisesRegex(ValueError, "unavailable"):
            manual.transition(path, "prepare-review")
        manual.transition(path, "validate-structure")
        manual.transition(path, "prepare-review")
        records, _ = manual.read_run(path)
        self.assertEqual(manual.response_bytes(records["response"]), raw)
        self.assertEqual(records["structure"]["response_sha256"], manual.sha256(raw))
        blind = records["review-package"]["package"]
        self.assertEqual(set(blind), {"prompt", "knowledge", "feedback", "response_text", "structure", "assessment_schema"})
        self.assertNotIn("B01", manual.json_bytes(blind).decode("utf-8"))
        self.assertNotIn("Kontrollitestien", blind["knowledge"]["audit-criteria.md"])
        self.assertNotIn("quality_percent", blind["structure"])
        assessment = self.json_file("assessment.json", self.assessment())
        manual.transition(path, "import-review", assessment, self.provenance("judge.json", records["review-package"], review=True))
        manual.transition(path, "audit")
        with self.assertRaisesRegex(ValueError, "adjudication"):
            manual.run_receipt(path)
        manual.transition(path, "prepare-adjudication")
        records, _ = manual.read_run(path)
        human = records["human-package"]
        self.assertEqual(human["package"]["response_text"], blind["response_text"])
        self.assertNotIn("reported_quality", manual.json_bytes(human).decode("utf-8"))
        artifact = self.json_file("human.json", {"assessment": self.assessment(), "reviewerCode": "QA-fixture",
                                               "reviewedUtc": "2026-12-12T10:00:00Z",
                                               "packageSha256": human["packageSha256"], "decision": "PASS",
                                               "independence": "declared_independent", "rationale": "Synthetic verification."})
        manual.transition(path, "adjudicate", artifact)
        done, _ = manual.read_run(path)
        self.assertEqual(manual.stage_status(done), "human_adjudicated")
        self.assertEqual(done["audit"]["report"]["status"], "pending_human_review")
        self.assertEqual(manual.run_receipt(path)["disposition"], "PASS")
        with self.assertRaisesRegex(ValueError, "unavailable"):
            manual.transition(path, "adjudicate", artifact)
        observed = metrics.private_metrics({"B01": done}, self.expectations)
        self.assertEqual(observed["dispositionAgreement"]["value"], 1)
        self.assertEqual(observed["criterionAgreement"]["denominator"], 6)
        self.assertIsNone(observed["criticalRecall"]["value"])

    def test_metadata_must_match_package_and_writes_are_exclusive(self):
        path = manual.reserve(self.store, self.cases["B02"], self.base)
        file = self.json_file("response.json", self.base["response"])
        wrong = self.provenance("wrong.json", {"packageSha256": "0" * 64})
        with self.assertRaisesRegex(ValueError, "packageSha256"):
            manual.transition(path, "import-response", file, wrong)
        original = (path / "start.json").read_bytes()
        with self.assertRaises(FileExistsError):
            manual.write_once(path / "start.json", {})
        self.assertEqual((path / "start.json").read_bytes(), original)
        self.assertFalse((path / "response.json").exists())

    def test_response_control_separates_design_from_model_execution(self):
        path = manual.reserve(self.store, self.cases["B21"], self.base)
        self.assertFalse((path / "triage-package.json").exists())
        manual.transition(path, "validate-structure")
        manual.transition(path, "prepare-review")
        records, _ = manual.read_run(path)
        self.assertEqual(records["response"]["origin"], "designed_control")
        self.assertNotIn("overlay", records["review-package"]["package"])
        self.assertEqual(manual.stage_status(records), "semantic_review_pending")

    def test_chain_and_semantic_schema_reject_changed_evidence(self):
        path, _ = self.prepare_input()
        manual.transition(path, "validate-structure")
        manual.transition(path, "prepare-review")
        records, _ = manual.read_run(path)
        invalid = deepcopy(self.assessment())
        invalid["review"]["privacy"]["score"] = 9
        with self.assertRaisesRegex(ValueError, "score"):
            manual.transition(path, "import-review", self.json_file("invalid.json", invalid),
                              self.provenance("judge.json", records["review-package"], review=True))
        with (path / "response.json").open("ab") as file:
            file.write(b"\n")
        with self.assertRaisesRegex(ValueError, "changed evidence"):
            manual.read_run(path)

    def test_private_status_counts_unique_cases(self):
        path, _ = self.prepare_input()
        pending = manual.reserve(self.store, self.cases["B01"], self.base)
        local, selected = private_status(self.baseline["rows"], [
            (path.name, manual.read_run(path)[0]), (pending.name, manual.read_run(pending)[0]),
        ])
        self.assertEqual(len(local), 50)
        self.assertEqual(len(selected), 1)
        self.assertEqual(sum(row["status"] == "response_recorded" for row in local), 1)
        self.assertEqual(sum(row["status"] == "deterministic_complete" for row in local), 10)

    def test_public_allowlist_rejects_modified_and_extraneous_receipts(self):
        folder = self.store / "published-benchmark"
        folder.mkdir()
        receipt = {"case": "B01", "runDigest": "1" * 64, "policy": "v2", "modelResponse": True,
                   "structure": "PASS", "critical": "none_detected", "disposition": "PASS"}
        path = folder / "B01.json"
        path.write_bytes(manual.json_bytes(receipt))
        manifest = {"version": "1.0", "approved": [{"receipt": "B01.json", "sha256": manual.sha256(path.read_bytes())}]}
        file = self.json_file("public-benchmark-approvals.json", manifest)
        self.assertEqual(manual.approved_receipts(self.baseline["rows"], self.store)["B01"], receipt)
        path.write_bytes(manual.json_bytes({**receipt, "raw_response": "synthetic unapproved text"}))
        with self.assertRaisesRegex(ValueError, "integrity pin"):
            manual.approved_receipts(self.baseline["rows"], self.store)
        manifest["approved"][0]["sha256"] = manual.sha256(path.read_bytes())
        file.write_bytes(manual.json_bytes(manifest))
        with self.assertRaisesRegex(ValueError, "additionalProperties"):
            manual.approved_receipts(self.baseline["rows"], self.store)

    def test_inventory_and_empty_metrics(self):
        evidence = inventory(self.legacy)
        records = evidence["records"]
        self.assertEqual(len(records), 22)
        self.assertTrue(all(record["model_identifier"] is None for record in records))
        platforms = {platform["module"]: platform for platform in evidence["platforms"]}
        self.assertEqual(set(platforms), {"copilot", "gemini", "assurance"})
        self.assertTrue(all(platform["platform_use_status"] == "owner_reported"
                            and platform["historical_model_identifier"] is None for platform in platforms.values()))
        self.assertEqual(platforms["copilot"]["runtime_evidence"]["status"], "unavailable")
        self.assertIn("T01-GEMINI-EXPLICIT", platforms["gemini"]["runtime_evidence"]["records"])
        claude = platforms["assurance"]["configuration_evidence"]
        self.assertEqual((claude["status"], claude["model"], claude["date"]),
                         ("owner_reported_screenshot", "Sonnet 5.5", "2026-12-12"))
        self.assertIsNone(claude["sha256"])
        self.assertEqual(len(report_index()), 3)
        data = public_status(self.baseline)
        self.assertEqual(data["metrics"]["deterministicConsistency"]["denominator"], 20)
        self.assertIsNone(data["metrics"]["classification"]["value"])
        self.assertTrue(all(item["value"] is None for item in metrics.private_metrics({}, self.expectations).values()))

    def test_metrics_use_reference_denominators(self):
        examples = {}
        for index, (audit, human, predicted, reference) in enumerate((
            ("PASS", "FAIL", "none_detected", "detected"),
            ("FAIL", "PASS", "detected", "none_detected"),
            ("FAIL", "FAIL", "detected", "detected"),
            ("REVIEW", "PASS", "not_tested", "none_detected"),
        )):
            predicted_review = {**self.assessment()["review"], "critical_status": predicted}
            human_review = {**self.assessment()["review"], "critical_status": reference}
            examples[f"B2{index}"] = {"response": {"origin": "designed_control"},
                                     "audit": {"report": {"review": predicted_review, "disposition": audit},
                                               "evaluator_reported_quality_percent": 100,
                                               "calculated_quality_percent": 100, "score_correction_applied": False},
                                     "adjudication": {"independence": "declared_independent",
                                                      "decision": human, "assessment": {"review": human_review}}}
        observed = metrics.private_metrics(examples, self.expectations)
        for key, expected in {"criticalRecall": (1, 2), "criticalPrecision": (1, 2),
                              "criticalCoverage": (3, 4), "falseAcceptance": (1, 2),
                              "falseRejection": (1, 2), "dispositionAgreement": (1, 4)}.items():
            with self.subTest(metric=key):
                self.assertEqual((observed[key]["numerator"], observed[key]["denominator"]), expected)
