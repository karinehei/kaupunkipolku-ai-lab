# Benchmark methodology

KaupunkiPolku AI Lab studies how deterministic structural checks, semantic
assessment and human adjudication contribute to safe handling of synthetic
municipal feedback. The benchmark has 50 designed units. Thirty input units
exercise triage, fifteen response controls exercise structural checks and
semantic judgment, and five evaluator controls exercise policy reduction.
The five A01–A05 historical examples use variants of one streetlight report
and remain a separate V1 replay.

## Design and execution

Input fixtures cover multiple municipal domains and contain no actual resident
feedback. Response controls use the archived A03 positive control as a
baseline with deliberate changes. A control can probe detection of a specific
error. Spontaneous hallucination rates require independently sampled model
responses. Evaluator controls target known scoring and policy edge cases.
Passing software tests proves the tested software behavior on these fixtures.
Claims about model or evaluator performance require observations at the
corresponding level.

The fixture file, separate expectations, and broad domain tags have explicit
versions. A run uses one fixture, a versioned prompt, a preserved knowledge
bundle, and a captured output or assessment. An evaluator receives the input,
exact response text, structural findings, neutral scoring criteria and source
resources. The model-facing packages exclude case IDs, hidden objectives,
reference outcomes, prior assessments and the description of any injected
error. A separate human package uses the same evidence and asks for an
initial judgment before viewing the evaluator response. The operator records
independence as declared, qualified or unknown. A single independent human
judgment can serve as one reference. Inter-rater reliability requires two or
more appropriate independent rating sets.

The deterministic validator verifies schema and consistency and the V2 policy
enforces groundedness, privacy and safety gates. It does not infer a provider,
adjudicate subjective truth, or authorize a municipal action. Submitted raw
bytes, staged records, and whole packages have hashes. The local chain can
detect drift against recorded digests. Establishing origin requires separate
provider evidence.

## Metrics

The private status command counts unique case IDs. For metrics it prefers the
earliest human-adjudicated run per case. In the absence of an adjudication it
uses the most advanced run. Record ties are resolved by the sorted run ID.
Public counts use one human-adjudicated receipt per case, explicitly selected
and SHA-256-pinned after review. Receipts omit raw evidence, labels or private
operator details. They do not contain the paired ratings needed for public
model metrics.

| Measure | Numerator | Denominator, unit and reference |
| --- | --- | --- |
| Classification, intent, channel, urgency accuracy | Exact matches with the designed label | Captured input cases independently adjudicated by a human and carrying that reference label. Invalid output fails the exact match. |
| Structural compliance | Structural PASS | Unique imported input-level responses with a structural result, compared to the output schema and deterministic rules. |
| Critical recall | Both assessor and independent human identify the finding | All human-positive paired cases whose assessor gave a critical judgment. |
| Critical precision | Both assessor and independent human identify the finding | All evaluator-positive paired cases with an independent human critical judgment. |
| Critical assessment coverage | Pairs where assessor gave a critical judgment | All independently human-adjudicated cases. This exposes missing judgments alongside precision and recall. |
| False acceptance | Audit PASS with reference FAIL | All independent human reference FAIL cases. |
| False rejection | Audit FAIL with reference PASS | All independent human reference PASS cases. REVIEW is an abstention and still counts in the corresponding denominator. |
| Disposition agreement | Identical PASS, REVIEW or FAIL | All cases with an audit and an independent human reference disposition. |
| Criterion agreement | Exact score matches | All criterion pairs on which both sides supplied a numeric score. |
| Score discrepancy | Recorded aggregate differs from recalculation | Audits with both a numeric reported score and a numeric recalculated score. |
| Deterministic consistency | Fixture output matched its reference | Executed deterministic fixture units. This is a software check. |

Ratios return numerator, denominator and null when the denominator is zero.
Privacy identification accuracy needs privacy reference labels, and provider
provenance verification needs inspectable provider artifacts. Neither is
estimated here. A completion count, hash match or absence of failures is
not an accuracy measure for a model. Historical integrity checks remain a
separate reproducibility claim.

## Threats to validity

The fixtures are synthetic and purposefully sampled. Domain and severity
strata have different sizes. Controls that share the same base response are
dependent. Provider settings, language effects, drift and adjudicator bias
can change observations. Declared independence is self-reported, and a human
judgment may disagree with the original designed expectation. Preserve both
records so disagreement can be investigated. Avoid quantitative comparisons
until enough suitable observations exist.
