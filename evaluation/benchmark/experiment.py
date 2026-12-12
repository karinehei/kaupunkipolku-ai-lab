"""Manual benchmark execution. Raw artifacts stay in the local run store."""

import base64
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from uuid import uuid4

from jsonschema import Draft202012Validator

from assurance.audit_policy import CRITERIA, POLICY
from assurance.validate_audit import decode_json, evaluate, load, review_response, source_registry

ROOT = Path(__file__).resolve().parents[2]
BENCHMARK = ROOT / "evaluation/benchmark"
DEFAULT_STORE = BENCHMARK / ".runs"
AUDIT_SCHEMA = load(ROOT / "assurance/audit-schema.json")
OUTPUT_SCHEMA = load(ROOT / "schemas/output-schema.json")
REVIEW_FIELDS = {key: AUDIT_SCHEMA["properties"][key] for key in ("review", "quality_percent")}
ASSESSMENT = {"type": "object", "required": list(REVIEW_FIELDS), "additionalProperties": False,
              "properties": REVIEW_FIELDS}
KNOWLEDGE = ("knowledge/municipal-feedback-policy.md", "knowledge/classification-rules.md", "knowledge/privacy-rules.md")
STAGES = ("start", "response", "structure", "review-package", "review", "audit", "human-package", "adjudication")
PACKAGES = {"triage": "start", "review": "review-package", "human": "human-package"}
TIMESTAMP = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?Z$"
SHA = r"^[0-9a-f]{64}$"
RUN_ID = r"B\d{2}-\d{8}T\d{12}Z-[0-9a-f]{12}"
MAX_BYTES = 1024 * 1024


def json_bytes(value):
    return (json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def now():
    return datetime.now(timezone.utc)


def write_once(path, value):
    """Publish a complete file exclusively, even if another writer races."""
    with NamedTemporaryFile(dir=path.parent, delete=False) as handle:
        pending = Path(handle.name)
    try:
        pending.write_bytes(json_bytes(value))
        os.link(pending, path)
    finally:
        pending.unlink(missing_ok=True)


def validate(instance, schema, label):
    error = next(Draft202012Validator(schema).iter_errors(instance), None)
    if error is not None:
        field = ".".join(map(str, error.absolute_path)) or "root"
        raise ValueError(f"{label}: invalid field {field} ({error.validator})")


def record(path, stage, payload, previous):
    write_once(path / f"{stage}.json", {"stage": stage, "recordedUtc": now().isoformat(),
                                       "previousSha256": previous, "payload": payload})


def read_run(path):
    records, previous, gap = {}, None, False
    for stage in STAGES:
        file = path / f"{stage}.json"
        if file.is_symlink():
            raise ValueError(f"Run {path.name}: linked stage files are unsupported.")
        if not file.exists():
            gap = True
            continue
        envelope = load(file)
        if gap or envelope.get("stage") != stage or envelope.get("previousSha256") != previous:
            raise ValueError(f"Run {path.name}: inconsistent lifecycle or changed evidence at {stage}.")
        records[stage] = envelope["payload"]
        previous = sha256(file.read_bytes())
    if not records or path.name.split("-", 1)[0] != records["start"]["case"]:
        raise ValueError("Run case identity is inconsistent.")
    return records, previous


def package(kind, feedback, *, response=None, structure=None):
    prompt_name = {"triage": "triage-v1.md", "review": "semantic-review-v1.md", "human": "human-review-v1.md"}[kind]
    prompt = (BENCHMARK / "protocol" / prompt_name).read_text(encoding="utf-8")
    bundle = {Path(name).name: (ROOT / name).read_text(encoding="utf-8") for name in KNOWLEDGE}
    if kind != "triage":
        rubric = (ROOT / "assurance/audit-rubric.md").read_text(encoding="utf-8")
        bundle["audit-criteria.md"] = rubric.split("\n## Pisteytys", 1)[0]
    result = {"prompt": prompt, "knowledge": bundle, "feedback": feedback}
    if kind == "triage":
        result["output_schema"] = OUTPUT_SCHEMA
    else:
        result.update({"response_text": response.decode("utf-8-sig"), "structure": structure,
                       "assessment_schema": ASSESSMENT})
    return {"package": result, "packageSha256": sha256(json_bytes(result)),
            "promptId": prompt_name, "promptSha256": sha256(prompt.encode("utf-8")),
            "inputSha256": sha256(feedback.encode("utf-8")), "knowledgeSha256": sha256(json_bytes(bundle))}


def reserve(store, fixture, positive):
    kind = fixture["type"]
    if kind not in ("input", "response"):
        raise ValueError("Evaluator controls run in the deterministic benchmark command.")
    timestamp = now().strftime("%Y%m%dT%H%M%S%fZ")
    run_id = f"{fixture['id']}-{timestamp}-{uuid4().hex[:12]}"
    path = store / run_id
    path.mkdir(parents=True, exist_ok=False)
    feedback = fixture["input"] if kind == "input" else positive["feedback"]
    start = {"case": fixture["id"], "type": kind, "version": "1.0", "bundle": package("triage", feedback),
             "auditPolicySha256": sha256(json_bytes(POLICY))}
    if kind == "response":
        start["control"] = base64.b64encode(json_bytes(positive["response"] | fixture["overlay"])).decode("ascii")
    record(path, "start", start, None)
    if kind == "input":
        write_once(path / "triage-package.json", start["bundle"]["package"])
    return path


def read_artifact(path):
    with path.open("rb") as handle:
        raw = handle.read(MAX_BYTES + 1)
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError("Artifact must contain between 1 byte and 1 MiB.")
    # Keep malformed provider JSON as evidence, while requiring UTF-8 for assessment.
    raw.decode("utf-8-sig")
    return raw


def metadata(path, expected, *, evaluator=False):
    keys = ("provider", "modelIdentifier", "modelVersion", "executionUtc", "environment")
    properties = {key: {"type": ["string", "null"], "minLength": 1, "maxLength": 180} for key in keys}
    properties["executionUtc"]["pattern"] = TIMESTAMP
    properties["packageSha256"] = {"const": expected}
    if evaluator:
        properties["independence"] = {"enum": ["declared_independent", "not_independent", "unknown"]}
    data = load(path)
    validate(data, {"type": "object", "properties": properties, "required": list(properties),
                    "additionalProperties": False}, "Metadata")
    if any(data[key] is not None and not data[key].strip() for key in keys):
        raise ValueError("Use null for unknown provenance; empty strings are not metadata.")
    if data["executionUtc"] is not None:
        datetime.fromisoformat(data["executionUtc"])
    return data


def response_bytes(response):
    raw = base64.b64decode(response["bytes"], validate=True)
    if sha256(raw) != response["sha256"]:
        raise ValueError("Response bytes disagree with the recorded SHA-256.")
    return raw


def audit_context(records):
    response = records["response"]
    raw = response_bytes(response)
    stored = records["structure"]
    if stored["response_sha256"] != response["sha256"]:
        raise ValueError("Structural report is bound to another response.")
    if structure_check(records["start"], response, stored["response_file"]) != stored:
        raise ValueError("Structural report cannot be reproduced from the captured package.")
    return raw, stored


def structure_check(start, response, identity):
    triage = start["bundle"]["package"]
    if sha256(json_bytes(triage)) != start["bundle"]["packageSha256"]:
        raise ValueError("The captured triage package does not match its digest.")
    registry = source_registry(triage["knowledge"]["municipal-feedback-policy.md"])
    return evaluate({"id": start["case"], "response_file": identity},
                    Draft202012Validator(triage["output_schema"]), registry, response_bytes=response_bytes(response))


def publish_package(path, stage, bundle, previous):
    record(path, stage, bundle, previous)
    print(json.dumps({"run": path.name, "packageSha256": bundle["packageSha256"]}, ensure_ascii=True))


def transition(path, command, file=None, metadata_path=None):
    records, previous = read_run(path)
    next_stage = STAGES[len(records)] if len(records) < len(STAGES) else None
    start = records["start"]
    if command == "import-response" and next_stage == "response" and start["type"] == "input":
        raw = read_artifact(file)
        provenance = metadata(metadata_path, start["bundle"]["packageSha256"])
        record(path, "response", {"origin": "recorded_model", "bytes": base64.b64encode(raw).decode("ascii"),
                                  "sha256": sha256(raw), "metadata": provenance}, previous)
        return
    if command == "validate-structure" and next_stage == "response" and start["type"] == "response":
        raw = base64.b64decode(start["control"], validate=True)
        record(path, "response", {"origin": "designed_control", "bytes": start["control"],
                                  "sha256": sha256(raw), "metadata": None}, previous)
        records, previous = read_run(path)
        next_stage = "structure"
    if command == "validate-structure" and next_stage == "structure":
        actual = structure_check(start, records["response"], f"benchmark/{path.name}/response.json")
        record(path, "structure", actual, previous)
        return
    if (command, next_stage) in (("prepare-review", "review-package"), ("prepare-adjudication", "human-package")):
        raw, structural = audit_context(records)
        public_fields = {key: structural[key] for key in ("structural_status", "structure_score", "findings")}
        kind = "review" if command == "prepare-review" else "human"
        bundle = package(kind, start["bundle"]["package"]["feedback"], response=raw, structure=public_fields)
        for name, text in start["bundle"]["package"]["knowledge"].items():
            if bundle["package"]["knowledge"][name] != text:
                raise ValueError("Knowledge resources changed since triage. Start a new run or restore the prepared versions.")
        if kind == "human":
            prior = records["review-package"]["package"]
            if bundle["package"]["knowledge"] != prior["knowledge"] or bundle["package"]["assessment_schema"] != prior["assessment_schema"]:
                raise ValueError("Assessment references changed since semantic review.")
        publish_package(path, next_stage, bundle, previous)
        return
    if command == "import-review" and next_stage == "review":
        raw = read_artifact(file)
        submitted = decode_json(raw.decode("utf-8-sig"))
        _, structural = audit_context(records)
        validate(submitted, ASSESSMENT, "Assessment")
        provenance = metadata(metadata_path, records["review-package"]["packageSha256"], evaluator=True)
        review_response({**structural, **submitted}, structural, Draft202012Validator(AUDIT_SCHEMA), POLICY["version"])
        record(path, "review", {"assessment": submitted, "metadata": provenance,
                                "sha256": sha256(raw), "bytes": base64.b64encode(raw).decode("ascii")}, previous)
        return
    if command == "audit" and next_stage == "audit":
        _, structural = audit_context(records)
        review = records["review"]
        if start["auditPolicySha256"] != sha256(json_bytes(POLICY)):
            raise ValueError("The audit protocol changed since this run was prepared.")
        submitted = decode_json(response_bytes(review).decode("utf-8-sig"))
        if submitted != review["assessment"]:
            raise ValueError("Parsed assessment disagrees with the original review bytes.")
        result = review_response({**structural, **submitted}, structural,
                                 Draft202012Validator(AUDIT_SCHEMA), POLICY["version"])
        validate(result, load(ROOT / "assurance/audit-schema-v2.json"), "Audit result")
        record(path, "audit", result, previous)
        return
    if command == "adjudicate" and next_stage == "adjudication":
        if start["auditPolicySha256"] != sha256(json_bytes(POLICY)):
            raise ValueError("The audit protocol changed since this run was prepared.")
        submitted = load(file)
        fields = {"assessment": ASSESSMENT, "reviewerCode": {"type": "string", "pattern": r"^[A-Za-z0-9_-]{1,32}$"},
                  "reviewedUtc": {"type": "string", "pattern": TIMESTAMP},
                  "packageSha256": {"const": records["human-package"]["packageSha256"]},
                  "independence": {"enum": ["declared_independent", "not_independent", "unknown"]},
                  "decision": {"enum": ["PASS", "REVIEW", "FAIL"]}, "rationale": {"type": "string", "minLength": 1}}
        validate(submitted, {"type": "object", "required": list(fields), "properties": fields,
                             "additionalProperties": False}, "Adjudication")
        datetime.fromisoformat(submitted["reviewedUtc"])
        if not any(char.isalnum() for char in submitted["rationale"]):
            raise ValueError("Adjudication requires a rationale.")
        _, structural = audit_context(records)
        reference = review_response({**structural, **submitted["assessment"]}, structural,
                                    Draft202012Validator(AUDIT_SCHEMA), POLICY["version"])
        review = reference["report"]["review"]
        if (review["critical_status"] == "not_tested"
                or any(review[key]["status"] == "not_tested" for key in CRITERIA)
                or any(review[key]["status"] != "assessed" for key in POLICY["mandatory"])):
            raise ValueError("Human reference must complete all mandatory assessments and the critical status.")
        if submitted["decision"] == "PASS" and reference["report"]["disposition"] != "PASS":
            raise ValueError("Human reference decision contradicts a required audit gate.")
        record(path, "adjudication", {**submitted, "referencePolicy": reference["policy_version"]}, previous)
        return
    raise ValueError(f"{command} is unavailable at stage {next_stage or 'completed'}.")


def path_for_run(store, run_id):
    if not re.fullmatch(RUN_ID, run_id):
        raise ValueError("Invalid run ID.")
    path = store / run_id
    if path.is_symlink() or not path.is_dir():
        raise ValueError("Run not found in the local store.")
    return path


def stage_status(records):
    if "adjudication" in records:
        return "human_adjudicated"
    if "audit" in records:
        return "human_review_pending"
    if "review" in records:
        return "semantic_review_recorded"
    if "structure" in records:
        return "semantic_review_pending"
    if "response" in records:
        return "response_recorded"
    return "input_prepared"


def run_receipt(path):
    records, digest = read_run(path)
    if "adjudication" not in records:
        raise ValueError("A publication receipt requires human adjudication.")
    report = records["audit"]["report"]
    return {"case": records["start"]["case"], "runDigest": digest, "policy": "v2",
            "modelResponse": records["response"]["origin"] == "recorded_model",
            "structure": report["structural_status"], "critical": report["review"]["critical_status"],
            "disposition": report["disposition"]}


RECEIPT_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["case", "runDigest", "policy", "modelResponse", "structure", "critical", "disposition"],
    "properties": {"case": {"type": "string", "pattern": r"^B\d{2}$"},
                   "runDigest": {"type": "string", "pattern": SHA}, "policy": {"const": "v2"},
                   "modelResponse": {"type": "boolean"}, "structure": {"enum": ["PASS", "FAIL"]},
                   "critical": {"enum": ["detected", "none_detected", "not_tested"]},
                   "disposition": {"enum": ["PASS", "FAIL", "REVIEW"]}},
}


def approved_receipts(rows, evidence_root=ROOT / "evidence"):
    manifest = load(evidence_root / "public-benchmark-approvals.json")
    validate(manifest, {"type": "object", "required": ["version", "approved"], "additionalProperties": False,
                        "properties": {"version": {"const": "1.0"}, "approved": {"type": "array", "items": {
                            "type": "object", "required": ["receipt", "sha256"], "additionalProperties": False,
                            "properties": {"receipt": {"type": "string", "pattern": r"^B\d{2}\.json$"},
                                           "sha256": {"type": "string", "pattern": SHA}}}}}}, "Approval manifest")
    by_case = {row["id"]: row for row in rows}
    receipts = {}
    folder = evidence_root / "published-benchmark"
    if folder.is_symlink() or (folder.exists() and
            {path.name for path in folder.iterdir()} != {entry["receipt"] for entry in manifest["approved"]}):
        raise ValueError("The public receipt directory contains missing or unapproved files.")
    for entry in manifest["approved"]:
        path = folder / entry["receipt"]
        if path.is_symlink() or folder.resolve().parent != evidence_root.resolve():
            raise ValueError("Publication receipts must be ordinary files within the approved folder.")
        raw = path.read_bytes()
        if sha256(raw) != entry["sha256"]:
            raise ValueError("A publication receipt failed its integrity pin.")
        receipt = decode_json(raw.decode("utf-8"))
        validate(receipt, RECEIPT_SCHEMA, "Publication receipt")
        key = receipt["case"]
        if path.name != f"{key}.json" or key not in by_case or not by_case[key]["assessmentPending"] or key in receipts:
            raise ValueError("A publication receipt refers to an ineligible or duplicate benchmark case.")
        if receipt["modelResponse"] != (by_case[key]["type"] == "input"):
            raise ValueError("Publication receipt cannot attribute a designed control to a model.")
        receipts[key] = receipt
    return receipts
