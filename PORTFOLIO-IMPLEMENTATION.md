# KaupunkiPolku AI Lab portfolio implementation

This report documents the original portfolio. The [V2 implementation report](V2-IMPLEMENTATION.md)
covers the current policy, benchmark, interface and release checks.

The bilingual portfolio is a static technical case study with five recorded,
synthetic feedback audit cases. It uses HTML, CSS, vanilla JavaScript, SVG and JSON.
The browser reads same-origin static files. The audit logic remains in Python.

## Files

| Path | Change |
| --- | --- |
| `docs/index.html` | Page landmarks, navigation, prototype notice and section layout. |
| `docs/styles.css` | Responsive layout, focus, reduced motion and status styling. |
| `docs/app.js` | Language switching, architecture controls, module details, replay, clipboard, score demonstration and dashboard filters. |
| `docs/.nojekyll` | Bypasses Jekyll for the static Pages bundle. |
| `docs/assets/architecture.svg` | Original conceptual architecture illustration. |
| `docs/assets/favicon.svg` | Original project mark. |
| `docs/data/audit-results.json` | Generated replay dataset for the five reviewed cases. |
| `docs/data/project-metadata.json` | Repository link and default Pages URL derived from the local Git origin. |
| `docs/data/translations.json` | English and Finnish interface text, case summaries and documentation. |
| `scripts/build_portfolio_data.py` | Evidence verification, deterministic dataset generation and optional GitHub origin configuration. |
| `scripts/portfolio-evidence.json` | Publication allowlist, review selection, expected dispositions and content pins. |
| `scripts/check_portfolio.py` | Static asset, anchor, source path and translation checks. |
| `.github/workflows/validation.yml` | Validates audit evidence and the static site, then deploys `docs/` from `main` on successful push or manual runs. |
| `.gitattributes` | Preserves original line endings and response bytes for five SHA-256-pinned files. |
| `.gitignore` | Excludes local browser review artifacts. |
| `README.md` | Adds setup, evidence selection, case onboarding and Pages configuration. |
| `PORTFOLIO-IMPLEMENTATION.md` | Records implementation, verification and release status. |

The existing validators, dependency pin, original responses and historical reports
were preserved. The three dedicated module reports were absent and are marked
unavailable in the interface.

## Relevant directory structure

```text
kaupunkipolku-ai-lab/
├── .github/workflows/validation.yml
├── assurance/
│   ├── validate_audit.py
│   └── reports/
├── diagnostics/
├── docs/
│   ├── .nojekyll
│   ├── index.html
│   ├── styles.css
│   ├── app.js
│   ├── assets/{architecture.svg, favicon.svg}
│   └── data/{audit-results.json, project-metadata.json, translations.json}
├── evaluation/
├── knowledge/
├── results/
├── schemas/
├── scripts/
│   ├── build_portfolio_data.py
│   ├── check_portfolio.py
│   └── portfolio-evidence.json
├── .gitattributes
├── .gitignore
├── README.md
├── PORTFOLIO-IMPLEMENTATION.md
└── requirements.txt
```

## Website functionality

- English and Finnish controls, a responsive menu, keyboard focus and a skip link.
- Selectable architecture with the purpose, inputs, outputs, validation and evidence
  for each component. Dashed connectors indicate conceptual handoffs.
- Expandable modules, four assurance layers, implementation documentation and governance.
- Case A01–A05 replay with original Finnish evidence, summaries, structural findings,
  semantic rationales, criterion scores, critical findings, human review status,
  provenance and copyable JSON.
- A05 calculation showing the original 50%, corrected 57.14% and 8/14 points.
  The critical privacy finding keeps the disposition at FAIL.
- Result filters, score bars, a criterion matrix and links from result cards to cases.

## Local verification

| Command | Exit | Observed result |
| --- | ---: | --- |
| `python context_integration_test.py` | 0 | All four resources assembled, 15 required schema fields. |
| `python run_validation_tests.py` | 0 | 5/5 regression tests matched the expected responses. |
| `python assurance/validate_audit.py` | 0 | 5/5 structural expectations matched. A01/A02 rejected and A03–A05 passed. |
| `python assurance/validate_audit.py --review assurance/reports/A0N-semantic-review.json` (N = 1–5, each run) | 0 each | FAIL, FAIL, PASS, FAIL, FAIL. Human review required in each case. |
| `python scripts/build_portfolio_data.py` | 0 | Generated the dataset after matching five canonical reports and response SHA-256 values. |
| `python scripts/build_portfolio_data.py --check` | 0 | The stored dataset matches regeneration. |
| `python scripts/check_portfolio.py` | 0 | Verified 16 local URLs, 29 source paths, bilingual case data, Pages metadata and the license copy. |
| `node --check docs/app.js` | 0 | JavaScript syntax valid. |

The legacy commands ran in a temporary copy to preserve the original diagnostic
and audit directories. The semantic judgments were replayed from recorded evidence.
The GitHub workflow awaits its first GitHub-hosted run. Local fixtures also confirmed
that the metadata configuration rejects credential-bearing origins and that the
publication gate rejects changed content.

## Browser QA

Playwright with Chromium tested 1440 × 900, 1024 × 768 and 390 × 844. The desktop
used the site root and tablet/mobile used the `/docs/` subpath. Checks included
navigation, keyboard controls, all five cases, both JSON copy actions, evidence
disclosure, the A05 calculation, filtering, language persistence, overflow,
HTTP failures and console errors. Axe checked supported WCAG 2.0–2.2 A/AA tags
and reported zero violations in the tested states. Manual screen reader testing
remains outstanding.

The local `.portfolio-qa/` directory contains `desktop.png`, `tablet.png`, `mobile.png`
and corresponding `*-integrity.png`, `*-replay.png` and `*-results.png` captures.

## Evidence integrity

| Case | Canonical run directory | Structure | Points | Quality | Audit |
| --- | --- | --- | ---: | ---: | --- |
| A01 | 20261210T153540759297Z | FAIL | 9/14 | 64.29% | FAIL |
| A02 | 20261210T154740339892Z | FAIL | 12/14 | 85.71% | FAIL |
| A03 | 20261210T155320653226Z | PASS | 14/14 | 100% | PASS |
| A04 | 20261210T160147861919Z | PASS | 7/14 | 50% | FAIL |
| A05 | 20261210T160622258137Z | PASS | 8/14 | 57.14% | FAIL |

A canonical reviewed report matches the current validator’s output based on the
recorded raw review. A01’s two reviewed copies are identical. The selected A02
report preserves the current raw review’s semantic rationale and corrects its
reported value of 85.7%. A03–A05 each have one matching reviewed report.

Generation checks report schemas, hashes the original response bytes and reruns
structural findings. It independently computes the score from the assessed criteria
and verifies the disposition against the validator and the publication manifest.
The export projects only the replay fields from content-pinned synthetic inputs
and reviews. The SHA-256 shown in the replay belongs to the repository response.
The displayed JSON may have different indentation.

## Release review and remaining limitations

- Reviewed the five synthetic response payloads, selected reports, municipal source
  references and publishable metadata. A05 mentions categories of personal data
  without containing actual values. A04’s guarantee is a deliberate negative control.
- Scanned the available text for common credential, contact information, Finnish identity
  code and machine-path patterns. The email-pattern hit was GitHub’s SSH username and host.
- The architecture review verified the local Git origin and scanned the two commits
  reachable from local refs for common credential and Finnish identity-code patterns
  and private filenames. The scan had no hits. Remote visibility and Pages status
  remain unverified.
- The Copilot module is documented as a use case. An agent export, run transcript and
  separately publishable implementation reports were unavailable in this workspace.
- Evaluator independence, live source freshness, production reliability and a completed
  human approval remain unverified. All five cases derive from one synthetic input.
- The portfolio was prepared locally. No push, visibility change or deployment occurred.

## Preview and deployment

From the repository root, run:

```powershell
python -m http.server 8000 --bind 127.0.0.1 --directory docs
```

Open [the local portfolio](http://127.0.0.1:8000/). If the Git origin changes,
run `python scripts/build_portfolio_data.py --configure-github` to refresh links
and print the default Pages URL. Set the publishing source in **Settings → Pages
→ Build and deployment → Source → GitHub Actions**. The workflow deploys
`docs/` after validation passes on a push or manual run from `main`.
[GitHub Pages publishing source](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)
