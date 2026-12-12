# Synthetic benchmark 1.0

This benchmark is separate from historical demonstrations A01–A05. The
unit of analysis is a single input, response control or evaluator control.

| Unit | Cases | Deterministic check | Recorded work pending |
| --- | ---: | --- | ---: |
| Input | 30 | Fixture and taxonomy validation | 30 |
| Response control | 15 | Structure and exact citation rules | 10 semantic checks |
| Evaluator control | 5 | Score and V2 decision checks | 0 |
| Total | 50 | 20 executed on response/evaluator units | 40 |

The 40 pending cases include 10 controls whose structural checks already ran.
None has a new recorded model response, semantic assessment or human adjudication.
The response controls overlay synthetic modifications on the archived positive
control. They are designed artifacts and are not presented as spontaneous
model output. Evaluator controls are policy inputs and contain no judge execution.

## Run or prepare

```text
python scripts/run_benchmark.py
python scripts/run_benchmark.py --prepare B01
```

[Fixtures](fixtures-v1.json) contain scenarios and metadata.
[Expectations](expectations-v1.json) contain the separate ground truth and
rationales. The [JSON schema](benchmark-schema.json) checks both contracts.
The preparation command emits only the feedback text for the selected input
unit. Build the response or assessment prompt from published task instructions,
municipal resources and the appropriate schema. Keep benchmark objectives,
expected labels, dispositions, findings and rationales outside model and judge
inputs. For response controls, apply the fixture overlay to response A03 while
keeping the expectation file outside the assessment context.

For input units, record the exact response, prompt version, model identifier and
date if available. For semantic checks, keep the assessment, evaluator metadata
and any independent human adjudication as distinct records. A disagreement or
unavailable artifact stays explicit. Publish only selected synthetic evidence
after review. Paid model access is unnecessary for deterministic controls.

## Metrics

The dashboard counts fixtures by test unit, evidence state and category.
Structural and evaluator decisions use distinct denominators of 15 and 5
within the 20 deterministic checks. Report classification or channel accuracy
over adjudicated input units with the corresponding expected label. Report
false acceptance over adjudicated cases that warrant rejection, false rejection
over adjudicated acceptable cases, and critical recall over adjudicated critical
cases. Agreement requires paired judgments. Arithmetic correction frequency
requires assessments with both reported and recomputed scores. Those benchmark
metrics are not yet evaluated. Fixture execution counts do not estimate model
performance or statistical significance.
