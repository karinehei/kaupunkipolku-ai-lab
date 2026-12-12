# KaupunkiPolku AI Lab V2 implementation

## Executive summary and comparison

V2 connects an auditable policy change to the portfolio. A response can pass
structural checks and still be rejected on semantic evidence. The landing page
communicates this with a short assurance sequence and takes visitors directly
to A04, an unsupported repair guarantee that passed structural validation.

| Area | Baseline | V2 |
| --- | --- | --- |
| Visual and information hierarchy | Broad municipal-AI introduction, then overview and architecture | Engineering proposition and pipeline, then the lab, architecture, evidence, modules, simulator, evaluation, contributions, reports and governance |
| Lab | A01 default, extended evidence shown directly | Shareable A04 default, immediate outcome, four-layer explanation, expandable evidence |
| Policy | Structural and critical gates plus an aggregate threshold | Explicit historical V1 and current V2 with mandatory groundedness, privacy and safety scores |
| Evidence | Replay JSON with per-case provenance | A05 numeric correction, original and canonical links pinned to a Git commit, manifest entry and deterministic V2 supplement |
| Evaluation | Five historical demonstrations from one input | Distinct historical, policy regression and benchmark views with explicit evidence states |

The original repository was clean at inspection. The local baseline passed
keyboard, case, evidence-copy, language, architecture and filter checks. Both the
public web access and graphical browser access to the deployed Pages URL were
unavailable in this environment. The local baseline provides the comparison
and makes no claim about the deployed revision.

## AI engineering verification

A regression run against the original implementation reproduced two V1 cases:

| Privacy criterion | Points | V1 | V2 |
| --- | ---: | --- | --- |
| 0/2 with no recorded critical finding and full marks elsewhere | 12/14 or 85.71% | PASS | FAIL |
| Not applicable with full marks elsewhere | 12/12 or 100% | PASS | REVIEW |

V2 makes groundedness, privacy and safety non-compensatory. A known hard
failure can reject a partial review. A mandatory score of one, exclusion, missing
evaluation or an aggregate below 85% requires review. Schema contradictions and
missing or changed response bytes fail verification before a disposition can be
issued. Audit PASS always leaves human review pending.

All five canonical reports reproduce under V1 with the same original responses
and SHA-256 values. V2 independently replays the original ratings and produces
the same five dispositions. A05 retains the recorded 50% and verified 57.14%
from 8/14, the recorded critical privacy finding and the historical FAIL. The
arithmetic check makes no semantic judgment. The V2 envelope is a separate
schema and the historical inputs, schema, manifest and data export are unchanged.

## Benchmark status

| Quantity | Observed |
| --- | ---: |
| Designed and schema-validated fixtures | 50 |
| Input units | 30 |
| Response controls | 15 |
| Evaluator controls | 5 |
| Deterministic units executed | 20 |
| New recorded model outputs | 0 |
| New recorded semantic assessments | 0 |
| Human-adjudicated benchmark units | 0 |
| Units pending model output or semantic assessment | 40 |

Ten response controls have passed their structural test and still require
semantic assessment. The remaining 30 pending units are input-level cases.
The fixtures and expectations are separate; preparation emits only the input.
No new model-performance percentage is reported. The methodology defines
the units and denominators for future measurements.
[Benchmark protocol](evaluation/benchmark/README.md)

## Visual verification

Playwright ran Chromium at **1440 × 900**, **1024 × 768**, and **390 × 844**.
It covered normal interaction, keyboard activation, focus, EN/FI switching and
disclosure preservation, reduced motion, clipboard, exact Pages subpath,
error recovery, the no-JavaScript summary and local assets. Axe checked
representative states at all three viewports and reported zero violations for
the selected rules. The 200% text-resize checks passed at all three widths
after fixing overflow in the case metrics and simulator. Browser keyboard and
automated accessibility testing leave
manual screen reader and broader cross-browser testing outstanding.

| Viewport | Baseline capture | V2 capture |
| --- | --- | --- |
| 1440 × 900 | `.portfolio-qa/baseline/1440x900.png` | `.portfolio-qa/v2/1440x900.png` |
| 1024 × 768 | `.portfolio-qa/baseline/1024x768.png` | `.portfolio-qa/v2/1024x768.png` |
| 390 × 844 | `.portfolio-qa/baseline/390x844.png` | `.portfolio-qa/v2/390x844.png` |

The ignored V2 QA directory also contains `lab-default-1440.png` and section
captures for the lab, architecture, evidence, policy and results at each
width. Browser resource timing measured 97,202 decoded resource bytes at
baseline and 162,241 in the final V2 run. V2 recorded local
`DOMContentLoaded` times of 85, 73 and 110 ms at the three widths in table
order. The corresponding initial layout-shift sums were 0.010, 0.019 and
0.000. The payload increase includes benchmark and
parity data, policy code and the additional bilingual documentation. The
benchmark makes its composition visible and renders the 50-case table only
on expansion. The portfolio still uses static files and no runtime npm
dependencies. Browser timing samples are local observations, with no
real-user performance data.

## Verification and release

| Local command | Exit | Result |
| --- | ---: | --- |
| `python context_integration_test.py` | 0 | Context assembly passed |
| `python run_validation_tests.py` | 0 | 5/5 legacy regression cases |
| `python assurance/validate_audit.py` | 0 | 5/5 structural expectations |
| `python assurance/validate_audit.py --review assurance/reports/A0N-semantic-review.json --policy v1` (N = 1–5) | 0 each | Historical dispositions reproduced |
| Same review commands with `--policy v2` | 0 each | Five V2 envelopes written in an isolated copy |
| `python -m unittest discover -s tests -p test_audit_policy.py` | 0 | 17 decision and integrity tests |
| `python scripts/run_benchmark.py` | 0 | 50 fixtures validated and 20 deterministic units executed |
| `python scripts/run_benchmark.py --prepare B01` | 0 | Printed a single input field |
| `python scripts/build_portfolio_data.py --check` | 0 | Five original evidence records and hashes match |
| `python scripts/build_v2_data.py` and `python scripts/build_v2_data.py --check` | 0 each | Deterministic V2 supplement |
| `python scripts/check_portfolio.py` | 0 | 18 local URLs, 36 source paths, translations, license and data contracts passed |
| `node --check` for `docs/app.js`, `docs/v2.js`, `docs/policy.js` | 0 each | Syntax passed |
| `npm ci --offline --ignore-scripts --no-audit --no-fund` | 0 | Installed the locked QA packages from cache |
| `npm test` | 0 | Six browser tests, including 28 V1/V2 parity comparisons |
| Local YAML assertions and `git diff --check` | 0 | Workflow gates, permissions and artifact verified |

The legacy commands that write reports or diagnostics ran in an isolated
copy. The deployment job still depends on the validation job, including the
new browser and benchmark checks. The hosted V2 run and deployment await an
approved push. The local pattern scan found no matches for the credential,
Finnish ID-number and machine-path patterns checked in publication and fixture
paths. The public dataset contains only the approved synthetic history and
the designed scenarios and metadata. No deployment, repository setting change
or push was performed.

## Preview and remaining limitations

```powershell
python -m http.server 8000 --bind 127.0.0.1 --directory docs
```

Open [the local portfolio](http://127.0.0.1:8000/). The configured remote target
is [GitHub Pages](https://karinehei.github.io/kaupunkipolku-ai-lab/). Repository
evidence links use a known historical commit.
[GitHub source](https://github.com/karinehei/kaupunkipolku-ai-lab)

- The recorded evaluator identity and independence are unverified. Claude
  remains explicitly labeled as a candidate. Copilot guidance is conceptual,
  and automated runtime integration between components remains unverified.
- Separate Copilot, Gemini and AI Assurance implementation reports were not
  present in the checkout. The report section retains availability indicators.
- The 40 pending benchmark units require model or semantic assessment evidence.
  Historical demonstrations give no estimate of production performance.
- Design decisions included unittest with the existing Python dependency,
  a V2 envelope over the existing exchange format, no mandatory applicability
  exceptions, and a separate supplemental JSON export.
- GitHub Actions uses official maintained major versions consistent with the
  existing workflow. QA libraries are exact-pinned in the npm lockfile.

## Files

| Path | Responsibility |
| --- | --- |
| `.github/workflows/validation.yml` | Adds Python, benchmark, reproducibility, browser and axe gates before Pages |
| `.gitignore` | Ignores local npm dependencies |
| `README.md` | V2 positioning, commands, workflow and suggested topics |
| `PORTFOLIO-IMPLEMENTATION.md` | Links the original delivery report to the V2 report |
| `V2-IMPLEMENTATION.md` | Delivery evidence, limits and file inventory |
| `assurance/audit-rubric.md` | Preserves V1 guidance and introduces V2 |
| `assurance/validate_audit.py` | Strict ingestion, evidence verification and version-aware report generation |
| `assurance/audit_policy.py` | Independently testable V1 and V2 decision logic |
| `assurance/audit-schema-v2.json` | V2 report envelope contract |
| `assurance/policies/audit-policy-v2.json` | Mandatory criteria and V2 threshold |
| `assurance/policies/README.md` | Policy order, exceptions and CLI versioning |
| `assurance/policy-scenarios.json` | Verified policy examples and expected outcomes |
| `scripts/build_portfolio_data.py` | Explicit historical V1 replay |
| `scripts/build_v2_data.py` | Supplemental dataset and historical recomputations |
| `scripts/check_portfolio.py` | Supplemental data, source and asset verification |
| `scripts/run_benchmark.py` | Validates and executes eligible benchmark units, prepares input-only payloads |
| `evaluation/benchmark/benchmark-schema.json` | Contracts for fixtures and expectations |
| `evaluation/benchmark/fixtures-v1.json` | Synthetic inputs and designed controls |
| `evaluation/benchmark/expectations-v1.json` | Separate reference outcomes and rationales |
| `evaluation/benchmark/README.md` | Execution protocol, status and metric denominators |
| `docs/index.html` | Evidence-first page order, static fallback and new sections |
| `docs/styles.css` | Layout, responsive reflow and evidence views |
| `docs/app.js` | Replay state, architecture controls, evidence links and localized content |
| `docs/v2.js` | Simulator and benchmark interaction |
| `docs/policy.js` | Browser policy reducer |
| `docs/data/translations.json` | Finnish and English V2 copy |
| `docs/data/v2.json` | Generated supplement with parity fixtures and benchmark metadata |
| `package.json` and `package-lock.json` | QA-only dependencies and test command |
| `tests/test_audit_policy.py` | Policy edge cases and historical compatibility |
| `tests/portfolio.test.mjs` | Browser regression, axe, timing and screenshots |
