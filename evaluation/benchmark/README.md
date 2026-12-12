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

## Run and inspect

```text
python scripts/run_benchmark.py
python scripts/run_benchmark.py --list --type input
python scripts/run_benchmark.py --status
python scripts/run_benchmark.py --prepare-batch --limit 5
```

[Fixtures](fixtures-v1.json) contain scenarios and metadata.
[Expectations](expectations-v1.json) contain the separate ground truth and
rationales. The [JSON schema](benchmark-schema.json) checks both contracts.
The batch selects B02, B06, B13, B31 and B39 across transport, environment,
formal routing, instruction handling and education urgency. It writes one
versioned `triage-package.json` per case in the ignored
`evaluation/benchmark/.runs/<RUN_ID>/` directory. Run `--prepare-run B02` for
an individual case. The legacy `--prepare B02` prints only the feedback text.
Use only the model-facing package in a fresh session. Keep fixtures,
classifications, expectations, control descriptions and prior ratings apart.

## Manual intake

Set `$run` to an existing run identifier from `--list --state input_prepared`.
Send the triage package to your chosen model and save its raw UTF-8 response in
a private directory. Use the same method for the evaluator with a fresh context.
An example sequence in PowerShell:

```powershell
python scripts/run_benchmark.py --show-package $run --stage triage
python scripts/run_benchmark.py --import-response $run --file $responseFile --metadata $responseMetadata
python scripts/run_benchmark.py --validate-structure $run
python scripts/run_benchmark.py --prepare-review $run
python scripts/run_benchmark.py --show-package $run --stage review
python scripts/run_benchmark.py --import-review $run --file $reviewFile --metadata $reviewMetadata
python scripts/run_benchmark.py --audit $run
python scripts/run_benchmark.py --prepare-adjudication $run
python scripts/run_benchmark.py --show-package $run --stage human
python scripts/run_benchmark.py --adjudicate $run --file $humanFile
python scripts/run_benchmark.py --status
```

Set each file variable to its private file path. For each metadata JSON file,
use the package digest printed by the corresponding preparation command. Fill
in the model identifier as displayed by the provider. Use JSON null for
unknown values. Example response metadata shape:

```json
{
  "packageSha256": "<digest printed at preparation>",
  "provider": null,
  "modelIdentifier": null,
  "modelVersion": null,
  "executionUtc": null,
  "environment": null
}
```

For review metadata add `"independence": "unknown"`, or use
`declared_independent` or `not_independent` based on the actual procedure.
If known, provide UTC timestamps as `YYYY-MM-DDTHH:MM:SSZ`. The review file
contains the object returned from the model with `review` and
`quality_percent`. For adjudication, wrap a separate assessment object as
`assessment` and add `reviewerCode` (pseudonymous), `reviewedUtc`,
`packageSha256`, `independence`, `decision` (PASS/REVIEW/FAIL), and
`rationale`. Record the human initial judgment before opening the evaluator's
rating. See [the human protocol](protocol/human-review-v1.md).

For a designed response control, run `--prepare-run B21` and
`--validate-structure $run`. The CLI applies the pinned A03 overlay locally
and records it as a designed control. Proceed with the blinded review. Do not
call `--import-response` for a control. Evaluator controls run with no flags
and require no external model.

Lifecycle stages are input prepared, response recorded, semantic review
pending after structural validation, semantic review recorded, human review
pending after V2 audit validation, and human adjudicated. Completion for input
and semantic response units requires human adjudication. Source-only response
controls and evaluator controls finish their deterministic exercise when its
expected result matches. The local status distinguishes unique cases and total
run attempts. Failed imports leave their stages pending. The archive stores
exact response bytes inside its integrity-checked record. A new execution gets
a new run ID. Existing stages reject overwrites.

## Metrics

The dashboard counts fixtures by test unit, evidence state and category.
Structural and evaluator decisions use distinct denominators of 15 and 5
within the 20 deterministic checks. Report classification or channel accuracy
over adjudicated input units with the corresponding expected label. Report
false acceptance over adjudicated cases that warrant rejection, false rejection
over adjudicated acceptable cases, and critical recall over adjudicated critical
cases. Agreement requires paired judgments. Arithmetic correction frequency
requires assessments with both reported and recomputed scores. Those benchmark
metrics are not yet evaluated for the prepared pilot. Fixture execution counts
do not estimate model performance or statistical significance. See
[methodology and exact denominators](METHODOLOGY.md) and
[evidence and publication](../../evidence/README.md).
