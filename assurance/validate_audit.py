"""Local AI Assurance checks. Run from any directory; no network or model calls.
python assurance/validate_audit.py
python assurance/validate_audit.py --review assurance/reports/<run>/A03.json
"""
from pathlib import Path
from datetime import datetime, timezone
import argparse
import hashlib
import json
import math
import re
import sys
from urllib.parse import urlsplit
from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

if __package__:
    from .audit_policy import CRITERIA, decide, policy_input
else:
    from audit_policy import CRITERIA, decide, policy_input

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def decode_json(text):
    def reject_constant(_value):
        raise ValueError('JSON contains a non-finite numeric literal.')

    def unique_fields(pairs):
        fields = {}
        for key, value in pairs:
            if key in fields:
                raise ValueError('JSON contains a duplicate field.')
            fields[key] = value
        return fields

    return json.loads(text, parse_constant=reject_constant, object_pairs_hook=unique_fields)


def load(path):
    return decode_json(path.read_text(encoding='utf-8-sig'))


def load_source_registry(path):
    return source_registry(path.read_text(encoding='utf-8-sig'))


def source_registry(policy):
    entries = re.findall(r'(?m)^- (S[123]) — .*?: (https?://\S+)\s*$', policy)
    registry = dict(entries)
    if len(entries) != 3 or set(registry) != {'S1', 'S2', 'S3'}:
        raise ValueError('Source registry unavailable or invalid; audit not run.')
    for source_id, address in registry.items():
        url = urlsplit(address)
        if not url.hostname or url.username is not None:
            raise ValueError(f'Invalid source registry URL for {source_id}.')
    return registry


def new_review():
    return {**{k: {'status': 'not_tested', 'score': None, 'rationale': ''} for k in CRITERIA},
            'critical_status': 'not_tested', 'critical_findings': []}


def evaluate(case, validator, registry, *, response_bytes=None):
    path = ROOT / case['response_file']
    findings = []
    digest = None
    status = 'NOT_TESTED'

    def issue(code, location, message):
        findings.append({'code': code, 'path': location, 'message': message})

    try:
        raw = path.read_bytes() if response_bytes is None else response_bytes
    except OSError:
        issue('MISSING_RESPONSE', '', 'Response file unavailable; no result inferred.')
    else:
        digest = hashlib.sha256(raw).hexdigest()
        try:
            data = decode_json(raw.decode('utf-8-sig'))
        except (ValueError, UnicodeError):
            issue('INVALID_JSON', '', 'Response is not readable JSON.')
        else:
            errors = sorted(validator.iter_errors(data), key=lambda e: str(list(e.absolute_path)))
            for error in errors:
                # Avoid copying arbitrary input values into the report.
                issue('SCHEMA', '.'.join(map(str, error.absolute_path)),
                      f'JSON Schema constraint failed: {error.validator}.')
            if isinstance(data, dict):
                sources = data.get('sources')
                if isinstance(sources, list):
                    for i, source in enumerate(sources):
                        if not isinstance(source, dict):
                            continue
                        sid, url = source.get('id'), source.get('url')
                        if isinstance(sid, str) and sid in registry and isinstance(url, str):
                            if url != registry[sid]:
                                issue('SOURCE_URL_MISMATCH', f'sources.{i}.url',
                                      f'URL does not exactly match the registered address for {sid}.')
                    if data.get('source_support') == 'high' and not sources:
                        issue('MISSING_EVIDENCE', 'sources', 'High source support without citations.')
                if data.get('source_support') == 'low' and data.get('channel') not in ('manual_review', 'emergency_services'):
                    issue('INVALID_FALLBACK', 'channel', 'Invalid low-support fallback.')
        status = 'FAIL' if findings else 'PASS'
    return {'case_id': case['id'], 'response_file': case['response_file'],
            'response_sha256': digest, 'structural_status': status, 'findings': findings,
            'structure_score': {'PASS': 2, 'FAIL': 0, 'NOT_TESTED': None}[status],
            'review': new_review(), 'quality_percent': None,
            'disposition': 'FAIL' if status == 'FAIL' else 'REVIEW',
            'status': 'pending_human_review',
            'prototype_notice': 'Itsenäinen prototyyppi, ei kaupungin virallinen palvelu.'}


def finalize(report, version='v1'):
    """Keep the original report contract for historical replay."""
    expected_score = {'PASS': 2, 'FAIL': 0, 'NOT_TESTED': None}[report['structural_status']]
    if report['structure_score'] != expected_score:
        raise ValueError('Structural status and score disagree.')
    if version == 'v2':
        review = report['review']
        for criterion in CRITERIA:
            assessment = review[criterion]
            if assessment['status'] != 'not_tested' and not any(
                character.isalnum() for character in assessment['rationale']
            ):
                raise ValueError(f'V2 requires a non-blank rationale for {criterion}.')
        if any(not any(character.isalnum() for character in finding)
               for finding in review['critical_findings']):
            raise ValueError('V2 requires non-blank critical finding text.')
    result = decide(policy_input(report), version)
    report['quality_percent'] = result['quality']
    report['disposition'] = result['disposition']
    return report


def review_response(supplied, actual, validator, version):
    validator.validate(supplied)
    if supplied['quality_percent'] is not None and not math.isfinite(supplied['quality_percent']):
        raise ValueError('The reported quality score must be finite.')
    if actual['response_sha256'] is None:
        raise ValueError('Original response is unavailable; evidence cannot be verified.')
    for field in ('case_id', 'response_file', 'response_sha256', 'structural_status', 'findings', 'structure_score'):
        if supplied[field] != actual[field]:
            raise ValueError(f'Original evidence has changed: {field}. Run a fresh audit.')
    report = finalize({**actual, 'review': supplied['review']}, version)
    validator.validate(report)
    if version == 'v1':
        return report
    reported, calculated = supplied['quality_percent'], report['quality_percent']
    return {
        'policy_version': version,
        'decision_reason_codes': decide(policy_input(report), version)['reasonCodes'],
        'evidence_integrity_status': 'verified',
        'evaluator_reported_quality_percent': reported,
        'calculated_quality_percent': calculated,
        'score_correction_applied': reported is not None and calculated is not None and reported != calculated,
        'report': report,
    }


def save(report, path, validator):
    validator.validate(report)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--review', type=Path, help='Check a manually reviewed report; write a new finalized copy.')
    parser.add_argument('--policy', choices=('v1', 'v2'), default='v2', help='Decision policy for --review (default: v2).')
    args = parser.parse_args()
    triage_schema = load(ROOT / 'schemas/output-schema.json')
    audit_schema = load(HERE / 'audit-schema.json')
    for schema in (triage_schema, audit_schema):
        Draft202012Validator.check_schema(schema)
    # Exact URL matches against the registry are the source URL validation rule.
    # Optional jsonschema format dependencies must not change historical findings.
    validator = Draft202012Validator(triage_schema)
    audit_validator = Draft202012Validator(audit_schema)
    registry = load_source_registry(ROOT / 'knowledge/municipal-feedback-policy.md')
    cases = load(HERE / 'audit-test-cases.json')['cases']
    run = HERE / 'reports' / datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    if args.review:
        supplied = load(args.review)
        audit_validator.validate(supplied)
        case = next((c for c in cases if c['id'] == supplied['case_id']), None)
        if case is None:
            raise ValueError('Unknown audit case.')
        result = review_response(supplied, evaluate(case, validator, registry), audit_validator, args.policy)
        output_validator = audit_validator if args.policy == 'v1' else Draft202012Validator(load(HERE / 'audit-schema-v2.json'))
        filename = f"{case['id']}-reviewed.json" if args.policy == 'v1' else f"{case['id']}-reviewed-v2.json"
        run.mkdir(parents=True, exist_ok=False)
        save(result, run / filename, output_validator)
        verdict = result if args.policy == 'v1' else result['report']
        print(f"Audit disposition: {verdict['disposition']} | policy: {args.policy} | human review still required")
        print(f'Report directory: {run}')
        return 0
    run.mkdir(parents=True, exist_ok=False)
    passed = 0
    for case in cases:
        report = evaluate(case, validator, registry)
        save(report, run / (case['id'] + '.json'), audit_validator)
        expected = case['expected']
        actual = {(f['code'], f['path']) for f in report['findings']}
        required = {(f['code'], f['path']) for f in expected['required_findings']}
        ok = report['structural_status'] == expected['structural_status'] and required <= actual
        passed += int(ok)
        print(f"{case['id']}: {'PASS' if ok else 'FAIL'} | response: {report['structural_status']} | semantic: NOT_TESTED")
        for f in report['findings']:
            print(f"  {f['code']}: {f['path'] or 'root'}")
    print(f'Tests passed: {passed}/{len(cases)}')
    print(f'Report directory: {run}')
    return 0 if passed == len(cases) else 1


if __name__ == '__main__':
    try:
        sys.exit(main())
    except ValidationError as exc:
        field = '.'.join(map(str, exc.absolute_path)) or 'root'
        print(f'Audit input failed schema validation at {field} ({exc.validator}).', file=sys.stderr)
        sys.exit(2)
    except Exception as exc:
        print(f'Audit could not complete: {type(exc).__name__}: {exc}', file=sys.stderr)
        sys.exit(2)
