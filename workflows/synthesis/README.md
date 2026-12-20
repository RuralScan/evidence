# AI-led T3/T6 synthesis

Before current candidate admission, apply [practice and NbS inclusion](../../handbook/nbs-inclusion.md). Preserve holds, exclusions and conditions when reusing reviewed evidence; prior approval alone does not pass the current scope check. This does not alter accepted historical packages.

AI authors scientific judgments. Code validates, packages and reads accepted outputs.
Authority: [method decision](https://github.com/RuralScan/method/issues/85#issuecomment-7052114229).
The [skill](../../.agents/skills/source-command-t3t6-synthesise/SKILL.md) provides the
scientific reasoning requirements. No automatic effect-scoring engine runs here.

Existing T3/T6 and T6E values remain frozen historical outputs. This workflow does not
relabel them as accepted AI results. T6E is outside the new contract. New accepted
outputs replace only explicitly named prior rows. The queue displays both historical
and accepted rows, with separate `effect_synthesis` status. Packages contain accepted
outputs only and therefore need not be complete recipes.

## Prepare and author

Check the [rating scope](../../.agents/skills/source-command-t3t6-synthesise/SKILL.md#rating-scope)
in the skill snapshot for four project-risk warnings and eight benefits. Carry any
applicable limitation into the rationale and comparison. The provisional starting
weights do not establish scientific acceptance.

Run from this repository, with Python 3.12 and the workflow dependencies used by CI
(numpy, requests, PyMuPDF, Pillow), plus Git and authenticated `gh` for acceptance.
The engine kept in [`engine/`](../../engine/README.md) supplies pinned structural
validators and definitions; it performs no scientific scoring. Use the commands below
with your actual paths and proposal ID.

```sh
python workflows/synthesis/run.py prepare --practice agroforestry --table T6 \
  --id agroforestry-t6-20261120 --task 'Review the authorised T6 cells' \
  --out /tmp/agroforestry-t6-proposal
```

This writes exactly four files:

- `inputs.json`: generated practice effect corpus, source records, review log,
  definitions, configuration hashes and method contract hash. Preserve exact bytes.
- `skill.md`: exact skill snapshot. Preserve exact bytes.
- `rows.csv`: empty table with the required header; AI authors the scientific rows.
- `proposal.json`: unscored worksheet. AI completes candidate dispositions, model,
  skill version, full prompt, exposed settings, reasoning and before/after comparison.

Every candidate in the broad practice corpus needs one `include`, `exclude`, `context`
or `hold` disposition, a reason and origin. Included evidence must be reviewed,
undropped and unheld, with verified source identity, quote and locator. Origin labels
and compatibility are scientific assertions requiring review; validation cannot prove
that two named origins are independent. The AI must justify evidence level, agreement,
confidence, direction/strength, uncertainty, context and sensitivity separately.

`replaces` maps old record IDs to `core.replacement_digest(old_row)`, calculated from
current queue rows. This fingerprint excludes old editorial-only fields, not scientific
values. New IDs need no replacement; existing IDs require one. A withdrawal sets
`action: "withdraw"`, names the prior rows and leaves `rows.csv` header-only. Otherwise
use `action: "replace"`. Each row needs `justification.rationale`; data deficiency sets
`justification.data_deficient: true`, with blank scientific classes and asset weights.
JSON-valued CSV cells use valid JSON; booleans are `true`/`false`; blank means null.

After authoring, update only the CSV hash in proposal metadata:

```python
import hashlib, json
from pathlib import Path

folder = Path("/tmp/agroforestry-t6-proposal")
p = json.loads((folder / "proposal.json").read_text())
p["rows_sha256"] = hashlib.sha256((folder / "rows.csv").read_bytes()).hexdigest()
(folder / "proposal.json").write_text(json.dumps(p, indent=2) + "\n")
```

```sh
python workflows/synthesis/run.py validate /tmp/agroforestry-t6-proposal
python workflows/synthesis/run.py stage /tmp/agroforestry-t6-proposal
```

Both print the proposal SHA-256 (a canonical hash of the four file hashes). Commit
`synthesis/proposals/<id>/` and publish it for review. Capture the full Git revision.
Validation does not accept science. New evidence or definitions require preparation
again, not editing the input snapshot to make an old proposal pass.

## Source verification for T3 and T6

Preparation records the verification basis for each source in
`inputs.json.source_identity`. No source or finding is edited. Use a checkout with
full Git history for the register migration and source operations.

- For new sources, replay the same committed acquisition record as the T4
  workflow. A changed or deleted admission cannot fall back to migration proof.
- For migrated sources, compare the current registered identity and committed
  acquisition row with the [protected migration](https://github.com/RuralScan/evidence/commit/3d734daa5cf5452b69a5a63c6815efae7be0181d).
  Require a full registered artifact SHA-1, matching citation, DOI, library
  path and URL, and a unique, acquired or extracted queue record without a
  duplicate marker. Require verified DOI when present. A title-only record
  requires a matching URL and verified title. The snapshot pins the migration
  revision and row hashes. Queue status or a source ID alone cannot verify a source.
- For the four repaired sources in [#214](https://github.com/RuralScan/evidence/pull/214)
  and [#216](https://github.com/RuralScan/evidence/pull/216), replay the recorded
  operation on its merge parent. The current committed source and acquisition
  rows must match the replay. The packet records the merge revision, operation
  path and hashes for the operation, source and acquisition row. Validation
  reconstructs the proof from the pinned history. Later repairs require their own
  review before adding another batch. A changed or deleted operation cannot
  confer verification. All finding-level review and scope checks still apply.
- For Cole, Pauw and Kahinda, replay [#221](https://github.com/RuralScan/evidence/pull/221)
  against its first parent using the protected edition plan. Both resulting
  tables must match the merge byte for byte. The shared operation verifies
  Cole's DOI, Pauw's report edition and Kahinda's 2006 symposium paper.
  Each has separate source and acquisition row hashes. The printed title
  variation applies only to the pinned Kahinda PDF. The source ID includes
  2007, but the 2007 publication is a different work.
  The check does not approve any finding or release a hold.
- For [the WOCAT questionnaire record](https://github.com/RuralScan/evidence/pull/229),
  preparation stores a separate `section_identity` entry for each matching
  finding from [the reviewed plan](../submissions/wocat_transcripts.json).
  Replaying the pinned operation checks the original plan and register
  fingerprints. The current source, acquisition row and finding must still
  match. Validation binds the selected version, transcript hash, section and
  field to the complete typed finding, including its quote, role and scope.
  Only ten named sections across nine questionnaires are in scope. The
  source itself remains unverified. PDF page records and other sections
  cannot inherit a match. The earlier transcript hashes remain unrecovered.
  Reproducing the transcripts requires the retained private files and the
  [registration workflow](../submissions/registration.md).
- Existing literal boolean verification on older inputs remains supported.
  Earlier snapshots retain their validation rules. Prepare again if the current
  inputs differ, including when the verification basis changes.

A supporting finding needs a verified source or its own verified questionnaire
section. Keep other candidates visible for disposition. Practice inclusion,
scientific review, hold checks and human acceptance of ratings still apply.
Reprepare affected proposals against the updated inputs.

## Broader effect summaries

New input packets include [evidence coverage and original scope](../../handbook/evidence-hierarchy.md).
Inspect broader and historical-scope evidence when a child has few direct findings.
Deduplicate finding IDs and originating studies; an empty child is not a zero effect.
Do not distribute a parent's result to its children or pool their T4 placement rules.

For a group summary, add the pinned group ID when preparing the proposal:

```sh
python workflows/synthesis/run.py prepare --practice agroforestry --table T6 \
  --group agroforestry__linear_plantings --id linear-effects-example \
  --task 'Assess shared effects and unresolved differences across linear plantings' \
  --out /tmp/linear-effects-proposal
```

The proposal carries `evidence_group_id`. Keep each output row's
`suitability_family_id` blank: this is a group summary, not a new family or an alias
for the retired linear family. The existing ordered CSV columns and pinned method
contract remain unchanged. Group metadata is part of the four-file proposal hash.

Group and practice summaries, and family judgments using broader or unresolved
historical evidence, require `justification.aggregation` on each row. For example:

```json
{
  "covered_families": ["agroforestry__wind_shelter"],
  "unresolved_families": ["agroforestry__boundary_planting", "agroforestry__contour_buffers"],
  "scope_rationale": "Explain what can be concluded at this level and its limits.",
  "conflict_note": "Describe conflicting findings, or explain why none were observed.",
  "evidence_applicability": {
    "<supporting evidence_id>": {
      "families": ["agroforestry__wind_shelter"],
      "rationale": "Explain the source-based applicability; do not infer sibling support."
    }
  }
}
```

Coverage and unresolved lists partition the target's families. Each supporting ID
needs its own applicability rationale. Direct broad evidence can support a group
summary while every child remains unresolved: use empty applicability family lists
and explain that limit. A source's known specific family cannot support a sibling.
Unresolved historical evidence can contribute only at a compatible broader level,
with empty child-applicability lists. Establishing a new child scope requires a
source-reviewed finding correction first. A broad argument does not change the
finding's stored scope or reuse its earlier approval for an EV correction.

Existing source, review, origin and data-deficiency checks still apply. The human
acceptance route below reviews the exact broader judgment, scope and conflicts.
Replacement hashes are taken from that group's own prior rows, not practice rows.

Accepted group outputs are published in `effect_synthesis.groups`, with the group ID,
exact rows, acceptance receipt and accepted/stale/held status. They are excluded from
`recipes` and from the runtime package. Use an authenticated `hold` on the scientific
proposal to challenge a group result; the existing rating-review route addresses
recipe rows and does not silently address group summaries. A later runtime consumer
would need an explicit group-aware contract. Historical proposals remain immutable.

## Scientific acceptance

An eligible human reviewer creates an **original** issue in RuralScan/evidence with
this exact body structure, substituting the actual ID, hashes and reason:

````text
RuralScan scientific acceptance v1
```json
{
  "proposal_id": "agroforestry-t6-20261120",
  "proposal_sha256": "<64-character hash printed by validate>",
  "proposal_revision": "<40-character Git commit containing the proposal>",
  "decision": "accept",
  "reason": "<scientific review of the exact judgments, not only file validity>"
}
```
````

Eligibility follows the existing submission policy: owner/member/collaborator or
maintainer-confirmed reviewer. The original issue author/body are authenticated; edited
bodies and bot receipts are rejected. A `hold` receipt uses the same proposal pin and
an explicit reason. Acceptance occurs once; after a hold use a new proposal.

```sh
python workflows/synthesis/run.py decision 123
```

This appends `synthesis/acceptances.jsonl` and rebuilds the publication queue. Submit
that change through a protected PR. CI verifies original receipts, proposal Git blobs,
append-only history and exact output replay. Proposals are immutable once published;
corrections use a new ID. A software PR or an evidence Keep vote does not approve a
scientific synthesis proposal. The agent must not invent a human acceptance.

## Package and consume

```sh
python workflows/synthesis/run.py package --out /tmp/accepted-effects
```

Publication re-authenticates scientific receipts and validates current inputs. Any held
or stale active output blocks the package. It exports exact accepted rows and explicit
withdrawals, never historical fallback values. T3 asset weights, when supplied, must
cover the six core hazards and sum to one; code supplies no missing weights. No class,
confidence, magnitude, family maximum, context transfer or equal weight is inferred.

The package has per-practice T3/T6 JSON, file hashes and a manifest with exact row hashes,
proposal hashes, input hashes, receipt numbers and statuses. Pin its printed manifest
SHA-256 independently in runtime configuration, not by reading the untrusted package:

```python
from pathlib import Path
from nbs_runtime.accepted_effects import AcceptedEffects

accepted = AcceptedEffects(
    Path("/path/to/accepted-effects"), manifest_sha256=TRUSTED_SHA256
)
row = accepted.row("agroforestry", "T6", "accepted_record_id")
```

Runtime verifies bytes, inventory and acceptance provenance, then returns the explicitly
selected row without modifying values or selecting a different context. Withdrawn or
missing rows cannot be read as values; their provenance remains inspectable. This is a
consumer boundary for accepted scientific outputs, not a new geospatial model.

Reproducibility means replaying exact accepted bytes, not re-running a model and assuming
the same scientific answer. Input changes mark accepted outputs stale without re-rating
them. Re-opened reviews and changed source metadata are part of that freshness check.
The contract is a pinned method definition, verified in CI against its immutable origin.
