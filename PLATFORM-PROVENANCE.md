# KaupunkiPolku AI Lab platform provenance

**Evidence review, finalized 13 December 2026.** This clarification uses the project owner's
platform-use statement and the repository evidence available at review. It updates
the descriptions used in the active portfolio. The implementation reports
[Portfolio](PORTFOLIO-IMPLEMENTATION.md), [V2](V2-IMPLEMENTATION.md),
[V2.1](V2.1-IMPLEMENTATION.md) and [V2.2](V2.2-IMPLEMENTATION.md) retain their
historical context. Earlier references to a Copilot concept or Claude as a
candidate reflect the information available at that time.

## Microsoft Copilot · Ohjeagentti

- **Confirmed from the repository.** The README describes a knowledge-based
  municipal guidance prototype intended to help residents identify a suitable
  service channel, understand instructions and escalate matters within defined
  boundaries. The municipal source notes are available. [Project design](README.md#2-moduulit) · [Municipal policy](knowledge/municipal-feedback-policy.md)
- **Owner report.** Microsoft Copilot was used to develop the guidance agent.
- **Execution and configuration.** A dedicated agent instruction bundle, Copilot
  knowledge configuration or export, runtime transcript, response recording and
  original implementation report were unavailable. The underlying model and
  version are unknown. This evidence supports stating the owner-reported
  implementation and the intended responsibilities.
- **Website wording.** “The project owner reports using Microsoft Copilot to
  develop this guidance prototype.” Finnish uses “Projektin omistaja kertoo
  toteuttaneensa palveluohjauksen prototyypin Microsoft Copilotilla.” The technical
  disclosure explains the missing artifacts. [Technical summary](docs/reports/index.html#copilot)

## Google Gemini · Feedback Triage

- **Confirmed from the repository.** Archived structured responses record a
  summary, category, intent, urgency, privacy risk, channel and source reasoning.
  The response schema, source registry, Python checks, and structural reports
  provide evidence of iteration. [Output schema](schemas/output-schema.json) ·
  [Structural test cases](assurance/audit-test-cases.json) · [Local checker](validate_response.py)
- **Owner report.** Google Gemini was used to develop the structured triage
  responses. The owner described iterative changes to instructions, knowledge
  and output format.
- **Execution and configuration.** We have archived response bytes and
  validation outcomes. A provider export, confirmed timestamp, execution
  environment, exact model/version, configuration screenshot and original
  implementation report were unavailable. The filenames identify repository
  examples and no exact model was inferred from them.
- **Website wording.** “The owner reports using Google Gemini for feedback
  triage. Archived responses reproduce the Python checks.” The Finnish
  disclosure describes the same distinction between platform use and evidence.
  [Technical summary](docs/reports/index.html#gemini)

| Archived input | Schema | Source check and overall outcome |
| --- | --- | --- |
| [T01-v1](results/T01-v1.json), A01 | Four invalid values in category, intent, urgency and privacy risk | URL checks were skipped on schema failure. The response itself supplied no citations and reported low source support. FAIL, exit 1. |
| [T01 Gemini skills v2](results/T01-gemini-skills-v2.json), A02 | PASS | Markdown wrappers in S1 and S2 caused exact URL mismatches. FAIL, exit 1. |
| [T01 Gemini skills v3](results/T01-gemini-skills-v3.json), A03 | PASS | Both registered URLs and cross-field checks passed. PASS, exit 0. |
| [Gemini-labelled explicit context](results/T01-gemini-explicit-context.json) | PASS | Two registered URL mismatches. FAIL, exit 1. |
| [ChatGPT-labelled explicit context](results/T01-chatgpt-explicit-context.json) | PASS | S1–S3 matched and cross-field checks passed. PASS, exit 0. |
| [T01 structural control](results/T01-control.json) | PASS | S1 and S2 matched and cross-field checks passed. PASS, exit 0. |

These observations concern one synthetic situation across several response
files. The A01 file reports that it could not access the source notes. That
statement establishes what the response said. The reason for the missing
source context remains unknown.

## Anthropic Claude · AI Assurance

- **Confirmed from the repository.** The audit instructions and rubric cover
  classification, channel, grounding, uncertainty, privacy, safety and critical
  findings. Five archived semantic assessments accompany A01–A05. Canonical
  reports reproduce the recorded decisions under V1. V2 enforces separately
  versioned risk-based acceptance criteria. Both policies preserve human review.
  [Audit instructions](assurance/audit-instructions.md) · [Rubric](assurance/audit-rubric.md) · [Versioned policies](assurance/policies/README.md)
- **Owner report.** Claude Projects was used for semantic evaluation. The owner
  describes a screenshot dated **12 December 2026** showing the project
  **KaupunkiPolku – AI Assurance**, **Sonnet 5.5**, **Moderate** thinking effort,
  project-specific audit instructions and knowledge resources.
- **Execution and configuration.** The attached brief described the screenshot.
  No original image or provider export was supplied for inspection or hashing.
  The Claude-named images under the local QA directory were screenshots of the
  portfolio, including the previous Finnish candidate label. No screenshot was
  copied into the public bundle. The reported selection describes a dated
  configuration. A01–A05 have no verified historical model identifier,
  evaluator independence or provider-side timestamp. The original implementation
  report was unavailable.
- **Website wording.** “The project owner reports using Claude Projects for
  semantic evaluation.” The technical disclosure attributes the dated
  configuration to the owner, states that the image was unavailable and keeps
  A01–A05 model attribution unknown. [Technical summary](docs/reports/index.html#assurance)

## Python, human responsibility and publication

Python is a model-independent verification layer. It checks JSON Schema,
enumerated values, exact source URLs, cross-field consistency, response
SHA-256, audit report structure, aggregate scores and policy dispositions.
Automated regression checks and reproducible exports use the saved evidence.
Those checks verify specified rules, bytes and arithmetic. Each claim about the
meaning or factual accuracy of a response needs its own review. Human approval
remains mandatory. The architecture distinguishes manual handoffs and a separate
Copilot guidance path from the Python checks. Automated provider integration is
future work.

The [existing evidence inventory](evidence/evidence-inventory.json) is now
schema version 1.1 and includes a platform section. Its states distinguish
owner-reported use, descriptions of missing screenshots, directly inspected
configuration evidence when available, archived responses, verified artifacts,
independently verified historical metadata when available, unknown model
versions and conceptual connections. Archived artifact IDs for A01–A05, their
raw and canonical digests and their source commit pins were preserved. Missing
original module reports are still marked unavailable.

## Verification and release

- `python validate_response.py results/<file>.json` was run for all six files
  listed above. The observed structural outcomes and exit codes are in the table.
- `python context_integration_test.py` assembled four resources.
  `python run_validation_tests.py` passed five checks.
  `python assurance/validate_audit.py` passed all five structural objectives.
- `python -m unittest discover -s tests -p test_*.py -v` passed all 26 Python tests.
- `python scripts/build_evidence_inventory.py --check`,
  `python scripts/build_portfolio_data.py --check` and
  `python scripts/build_v2_data.py --check` verify inventory, historic SHA-256
  and audit results, and reproducible policy and benchmark data.
- `python scripts/run_benchmark.py` validated 50 fixtures and ran 20
  deterministic units. Forty cases still await assessment.
- `python scripts/check_portfolio.py` passed for 43 local URLs, 41 source paths,
  bilingual labels and six scenario references. JavaScript syntax checks also
  passed for `docs/app.js`, `docs/overview.js`, `docs/v2.js` and `docs/policy.js`.
- `$env:PORTFOLIO_CROSS_BROWSERS = 'webkit'` followed by `npm.cmd test` exited 0.
  Thirteen tests passed, including Chromium, WebKit and automated accessibility
  checks. The optional Firefox test was skipped.

**READY WITH LIMITATIONS.** The public update can describe all three owner-reported
platforms. Publication of a provider screenshot or assignment of a specific
historical model would require separate evidence and approval. The page
contains no new live service or provider request. No commit, push or deployment
was performed by the assistant.

## Files updated

`README.md`, `PLATFORM-PROVENANCE.md`, `evidence/README.md`,
`evidence/evidence-inventory.json`, `evidence/evidence-inventory.schema.json`,
`scripts/build_evidence_inventory.py`, `scripts/check_portfolio.py`,
`docs/index.html`, `docs/data/translations.json`, `docs/app.js`,
`docs/styles.css`, `docs/executive-summary.html`, `docs/reports/index.html`
`tests/portfolio.test.mjs` and `tests/test_benchmark_lifecycle.py`.
