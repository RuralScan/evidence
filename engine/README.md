# Engine

This folder holds the compiler that builds the evidence registers, the review queue
and the recipe candidate. The register writer, the register check and the synthesis
tools run this copy. They no longer fetch it from another repository.

## Where it came from

The files were copied without changes from
[CIAT/nbs_ruralscan](https://github.com/CIAT/nbs_ruralscan) at revision
`e43c42bd581dba791ce1f1697b6b41952ab0cfe3`. That is the revision the register
workflows were already pinned to. The copy covers `src/`, `scripts/`, `schema/`,
`pipeline/` and the JSON files directly under `docs/review/`. Files changed since
the copy are listed below.

`MANIFEST.json` lists every file with its Git blob id and file mode. For an unchanged
file the same id appears in `git ls-tree -r e43c42bd581dba791ce1f1697b6b41952ab0cfe3`
in the upstream repository, so any file can be compared with its original.

The upstream files are published under the MIT licence. `LICENSE` in this folder is
the upstream licence file. Author and source credits inside the files are kept as
they were written.

## Changes since the copy

The number checker is the upstream file at revision
`42c97d9db6cda9dd7eeb87046647f9158bf1d856`. The identity and intake files are
derived copies with the local chapter-verification changes described below.

| File | What changed |
|---|---|
| `src/nbs_ruralscan/schema_tools/check_numbers.py` | Adds the hazard-year benefit rule (method decision `t3t6_hazard_year_increment`). |
| `src/nbs_ruralscan/schema_tools/evidence_intake.py` | Applies the hazard-year rule, checks primary and supplementary quote pages against the verified chapter and accepts the [current PDF extraction stamp](../rulesets/README.md) v1.10.3. Private inclusion checks remain part of staging. |
| `src/nbs_ruralscan/ingest/integrity.py` | Recognises a unique exact title immediately beneath a numbered chapter heading, and returns its page scope up to the next different chapter. Body and bibliography mentions cannot establish chapter identity. |

The rule covers a source that reports the same practice and outcome in a hazard year
and in normal years. The hazard benefit is the hazard-year effect minus the normal-year
effect. A finding may store that difference although the number is not in the quote,
when it also records both source figures, those figures are in the quote, and the
stored value reproduces exactly.

In `MANIFEST.json` a changed file keeps the id it had when copied under `upstream`.
When its present content is the upstream file at a later revision, `revision` names
that revision.

## Archived material omitted from the working engine

This is a derived subset of the upstream tree. The historical project audit files
under `pipeline/t4_audit/` (205 files) and design artefacts under `schema/design/`
(16 files) are omitted from the working engine. `MANIFEST.json.omitted` retains
each original path, blob ID and mode. Together, active and omitted entries still
reconcile exactly to the original upstream tree. No source/evidence register,
review decision, licence or author credit is removed.

The immutable upstream revision above retains the complete scientific and review
content unchanged. Recover an omitted file from that revision when reproducing an
old audit; this working engine does not ship project records. Historical audit
scripts that explicitly read those folders require the full archived checkout.
The current register writer, review queue and recipe candidate do not depend on
them; before/after builds reproduce the same published bytes. This is not a history
rewrite or a claim that the removed content has disappeared from earlier commits.

## Rules for changes

- Run `python workflows/local_engine.py verify` to confirm the folder still matches the
  manifest. The register check runs the same test.
- A change to a file here must update its entry in `MANIFEST.json` in the same pull
  request and keep the upstream id under `upstream`, so the change stays visible.
  List the file under "Changes since the copy" above.
- A pull request that changes this folder must not also change the registers. The
  register check refuses the combination, so an engine change and a register change
  can never hide each other.
- The copies of register tables under `schema/` and `pipeline/` are the state at the
  upstream revision. The workflows overlay the current tables from `registers/` and
  `configuration/` before they run. Do not edit the copies here to change evidence.

## Reusable code clean-up

The following files are derived copies. Personal references in comments and
docstrings were replaced with neutral review references; scientific decision dates,
IDs, quoted scientific wording and numerical rules are retained. Runtime provenance
strings and historical register/review records remain unchanged.

Contact details are operator configuration: `NBS_CONTACT_EMAIL` supplies the
Crossref contact and acquisition User-Agent. Crossref also works without it.
Unpaywall requires it (or an explicit `email` argument) and refuses a DOI lookup
without contact configuration. Discovery no longer defaults to a named assignee;
use `--assigned` when an assignment is intended. These utilities do not authorise
register edits outside the protected submission workflow.

- `scripts/build-rating-setters.py`
- `scripts/build-review-batch.py`
- `scripts/log-cited-originals.py`
- `scripts/log-primary-references.py`
- `scripts/ocr-scan.py`
- `scripts/rank-review-targets.py`
- `scripts/render-crops.py`
- `scripts/synthesise-t3t6.py`
- `src/nbs_ruralscan/ingest/acquisition_queue.py`
- `src/nbs_ruralscan/ingest/wocat.py`
- `src/nbs_ruralscan/recipe/cell_synthesis.py`
- `src/nbs_ruralscan/recipe/evidence.py`
- `src/nbs_ruralscan/recipe/prose.py`
- `src/nbs_ruralscan/recipe/t3t6_build.py`
- `src/nbs_ruralscan/runtime/scorecard.py`
- `src/nbs_ruralscan/schema_tools/access_status.py`
- `src/nbs_ruralscan/schema_tools/check_bands.py`
- `src/nbs_ruralscan/schema_tools/check_context.py`
- `src/nbs_ruralscan/schema_tools/check_quote.py`
- `src/nbs_ruralscan/schema_tools/check_scope.py`
- `src/nbs_ruralscan/schema_tools/check_species.py`
- `src/nbs_ruralscan/schema_tools/discovery_registration.py`
- `src/nbs_ruralscan/schema_tools/evidence_intake.py`
- `src/nbs_ruralscan/schema_tools/generate.py`
- `src/nbs_ruralscan/schema_tools/migrate_effects.py`
- `src/nbs_ruralscan/schema_tools/review_server.py`
- `src/nbs_ruralscan/schema_tools/verify_metadata.py`
