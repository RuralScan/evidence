# Engine

This folder holds the compiler that builds the evidence registers, the review queue
and the recipe candidate. The register writer, the register check and the synthesis
tools run this copy. They no longer fetch it from another repository.

## Where it came from

The files were copied without changes from
[CIAT/nbs_ruralscan](https://github.com/CIAT/nbs_ruralscan) at revision
`e43c42bd581dba791ce1f1697b6b41952ab0cfe3`. That is the revision the register
workflows were already pinned to. The copy covers `src/`, `scripts/`, `schema/`,
`pipeline/` and the JSON files directly under `docs/review/`. Derived files have changed since the copy. They are listed below.

`MANIFEST.json` lists every file with its Git blob id and file mode. For an unchanged
file the same id appears in `git ls-tree -r e43c42bd581dba791ce1f1697b6b41952ab0cfe3`
in the upstream repository, so any file can be compared with its original.

The upstream files are published under the MIT licence. `LICENSE` in this folder is
the upstream licence file. Author and source credits inside the files are kept as
they were written.

## Changes since the copy

Two files were updated to the upstream files at revision
`42c97d9db6cda9dd7eeb87046647f9158bf1d856`, taken without edits.

| File | What changed |
|---|---|
| `src/nbs_ruralscan/schema_tools/check_numbers.py` | Adds the hazard-year benefit rule (method decision `t3t6_hazard_year_increment`). |
| `src/nbs_ruralscan/schema_tools/evidence_intake.py` | Applies that rule when a finding is submitted. |

The rule covers a source that reports the same practice and outcome in a hazard year
and in normal years. The hazard benefit is the hazard-year effect minus the normal-year
effect. A finding may store that difference although the number is not in the quote,
when it also records both source figures, those figures are in the quote, and the
stored value reproduces exactly.

In `MANIFEST.json` a changed file keeps the id it had when copied under `upstream`.
When its present content is the upstream file at a later revision, `revision` names
that revision.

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
