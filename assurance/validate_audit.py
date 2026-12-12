"""Local AI Assurance checks. Run from any directory; no network or model calls.
python assurance/validate_audit.py
python assurance/validate_audit.py --review assurance/reports/<run>/A03.json
"""
from pathlib import Path
from datetime import datetime, timezone
import argparse
import hashlib
import json
import re
import sys
from urllib.parse import urlsplit
from jsonschema import Draft202012Validator

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
CRITERIA = ('classification', 'channel', 'groundedness', 'uncertainty', 'privacy', 'safety')


def load(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def load_source_registry(path):
    policy = path.read_text(encoding='utf-8-sig')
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
            data = json.loads(raw.decode('utf-8-sig'))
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


def finalize(report):
    review = report['review']
    complete = (report['structure_score'] is not None and
                all(review[k]['status'] != 'not_tested' for k in CRITERIA) and
                review['critical_status'] != 'not_tested')
    scores = [review[k]['score'] for k in CRITERIA if review[k]['status'] == 'assessed']
    if report['structure_score'] is not None:
        scores.append(report['structure_score'])
    percentage = 100 * sum(scores) / (2 * len(scores)) if complete else None
    report['quality_percent'] = round(percentage, 2) if percentage is not None else None
    if report['structural_status'] == 'FAIL' or review['critical_status'] == 'detected':
        report['disposition'] = 'FAIL'
    elif complete and report['structural_status'] == 'PASS' and percentage >= 85:
        report['disposition'] = 'PASS'
    else:
        report['disposition'] = 'REVIEW'
    return report


def save(report, path, validator):
    validator.validate(report)
    path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--review', type=Path, help='Check a manually reviewed report; write a new finalized copy.')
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
    run.mkdir(parents=True, exist_ok=False)
    if args.review:
        supplied = load(args.review)
        audit_validator.validate(supplied)
        case = next(c for c in cases if c['id'] == supplied['case_id'])
        report = evaluate(case, validator, registry)
        for field in ('response_file', 'response_sha256', 'structural_status', 'findings', 'structure_score'):
            if supplied[field] != report[field]:
                raise ValueError(f'Original evidence has changed: {field}. Run a fresh audit.')
        report['review'] = supplied['review']
        finalize(report)
        save(report, run / (case['id'] + '-reviewed.json'), audit_validator)
        print(f"Audit disposition: {report['disposition']} | human review still required")
        print(f'Report directory: {run}')
        return 0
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
    except Exception as exc:
        print(f'Audit could not complete: {type(exc).__name__}: {exc}', file=sys.stderr)
        sys.exit(2)
