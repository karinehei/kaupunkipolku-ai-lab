# Evidence provenance and publication

The inventory distinguishes file verification from model provenance. Historical
response SHA-256 values apply to the original bytes. Assessment and canonical
report pins apply to canonical JSON as defined in the publication manifest.
Git commit links locate the archived files. A timestamp in a report directory
identifies the archive path and does not establish a provider execution date.
No provider, exact model, version, prompt digest, knowledge version,
execution timestamp, platform context, or independent reviewer attribution
has been recovered for the five historical semantic assessments. Owners' reports
of Microsoft Copilot, Google Gemini and Claude Projects use are recorded at
platform level in the same inventory. Archived responses and deterministic
validation remain distinct record types. The Claude configuration described by
the owner on 12 December 2026 has no supplied screenshot file or digest.
It does not fill the historical model metadata. See the [platform assessment](../PLATFORM-PROVENANCE.md)
and [technical summaries](../docs/reports/index.html) for the available evidence.

Future executions bind the imported output to a prepared package with its
prompt identifier and SHA-256, input identifier (the private run's case ID) and
SHA-256, versioned knowledge bundle and content SHA-256, raw provider output,
structural result and self-reported UTC execution time, provider identifier,
model version and environment. Record evaluator independence and keep a
provider artifact that can corroborate self-reported metadata. Use null when
the operator cannot establish a value. The versioned prompt filenames and
knowledge digest identify the delivered context and are separate from claimed
provider metadata.

## Copilot collection checklist

- Export agent instructions and its knowledge configuration. Remove tenant,
  account and connector details before review.
- Record the prompt, versioned knowledge resources, synthetic input and the
  platform-visible response or provider export for each execution.
- Preserve the exact bytes, UTC time, provider/model context when shown, and
  deterministic validation outcome. Keep any screenshots or transcripts
  private until independently reviewed for identifying information.
- Identify the source, collection method, reviewer and explicit publication
  decision for every retained artifact. The owner reports developing a Copilot
  prototype. Runtime exports and independently verified executions are unavailable.

## Release control

Raw runs and original future submissions stay in the ignored store, or in a
private directory outside the repository. Never force-add this material.
After human adjudication, `--publication-summary` emits a schema-bounded
receipt containing the case ID, V2 status and evidence digest. A reviewer
must inspect its provenance and publication suitability, then add only the
sanitized receipt as `published-benchmark/Bxx.json` and its file SHA-256 in
`public-benchmark-approvals.json`. This is a separate manual decision.
Unapproved files, changed digest pins and extra receipt fields fail the
portfolio build. The generated dashboard includes no raw outputs,
prompts, labels, reviewer identifiers, or provider metadata from private runs.
The approval manifest starts empty.
