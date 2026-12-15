# Rural Scan evidence workbench

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25051735.svg)](https://doi.org/10.5281/zenodo.25051735)

This repository will document and run the evidence workflow behind Rural Scan: discovery, screening, acquisition, extraction, validation, human review and compilation into candidate analytical tables.

Use the [submission desk](workflows/submissions/README.md) to send T4 and T3/T6 extraction proposals or finding votes to public issues in RuralScan/evidence. The workflows below run locally. Use the [protected register workflow](workflows/submissions/README.md#apply-approved-submissions) to apply decisions in RuralScan. [Which records can I update?](workflows/submissions/README.md#which-records-can-i-update)

The [register baseline](registers/manifest.json) identifies the reviewed records at the merge of CIAT #691. [Inspect and verify the starting registers](workflows/evidence_snapshot/README.md#register-migration-seed).

Open the read-only workbook to follow a recipe row to its evidence, find a registered source or inspect a recorded search. [Download and use the public workbook](workflows/public_workbook/README.md)

Browse the six practices to see which hazards, suitability variables, scorecard effects and economic indicators have compiled rows. Each row links to its pinned source record. [Open the recipe index](publication/recipes/README.md)

Use the operator handbook for an AI-assisted or manual run. It provides task briefs for searching, screening and extracting evidence, and shows how to record which instructions were used. [Run an assisted evidence search and extraction](handbook/assisted-evidence-run.md)

Check whether an intervention belongs to the requested practice and meets NbS criteria before current extraction or reuse. [Inclusion protocol](handbook/nbs-inclusion.md) · [Agent instructions](AGENTS.md)

## Citation and archive

[All versions on Zenodo](https://doi.org/10.5281/zenodo.25051735) · [Archived release v0.0.1](https://doi.org/10.5281/zenodo.25051738) · [RuralScan Zenodo collection](https://zenodo.org/communities/ruralscan/)

The DOI badge identifies this repository across all archived versions. For reproducibility,
cite the specific version you used; the default branch may contain changes made after that release.

## Evidence meaning and source limitations

Read the [registry and source guide](https://github.com/RuralScan/method/blob/main/methodology-reference/content/evidence-registry.md) and [T4 synthesis and weighting guide](https://github.com/RuralScan/method/blob/main/methodology-reference/content/suitability-synthesis.md). Current intake distinguishes knowledge basis from extraction format; [classification migration and compatibility](workflows/extraction/classification.md) explain how historical records remain reproducible.

## Runnable workflows

Find sources, screen a bounded result set and prepare a candidate bundle. The guide includes an offline replay and a dry run against the CIAT registrar. [Run discovery and screening](workflows/discovery/README.md)

Check a screened citation, acquire the source and verify its identity. The WOCAT manual example can be replayed from the publisher or a private copy. [Run source verification and acquisition](workflows/acquisition/README.md)

Locate a source passage and stage an evidence claim for review. [Extract the WOCAT terrace rainfall observation](workflows/extraction/README.md)

Restore the seven committed evidence tables, with optional clarification history, evidence gaps, citation traces and review priorities. [Reproduce committed evidence updates](workflows/evidence_snapshot/README.md)

Choose a workflow by the file you have. Browser backups, downloaded CSVs and server decisions each preserve different parts of a review session. [Find the right review record](handbook/review-records.md)

Preview saved decisions against a verified export to count approvals, soft drops, conflicts and clarifications. Try the three-record example first. [Preview a review batch](workflows/review_preview/README.md)

Preserve staged extraction files and check which evidence IDs have landed at a chosen CIAT revision. [Checkpoint a staged batch](workflows/extraction/checkpoint.md)

Preview a downloaded review CSV and see what a repeated import would do to evidence or compiled-row history. [Preview browser review exports](workflows/review_exports/README.md)

Rehearse restoring browser drafts and feedback into a fresh or already-used profile. [Check a browser backup](workflows/browser_backup/README.md)

## Worked example

Replay screening, source verification and extraction in one command, then reproduce the reviewed bench-terrace rainfall row from its historical inputs. [Run the terrace rainfall example](examples/terrace-rainfall/README.md)

Practice entering a source, correcting a claim and resolving a review question on disposable records. The exercise ends with an independent six-practice candidate rebuild. [Try the evidence handoff exercise](examples/evidence-challenge/README.md)

Rebuild the six-practice candidate release and check how many analytical rows and selectable functions each practice contributes. [Check the candidate release](workflows/recipe_release/README.md) · [View the verified counts](workflows/recipe_release/counts.md)

## Planned structure

| Directory | Purpose |
|---|---|
| `handbook/` | Operator and reviewer instructions, examples and recovery procedures |
| `registers/` | Source, claim and search records |
| `rulesets/` | Current instructions and immutable historical versions |
| `workflows/` | Model-neutral workflow stages and tool-specific adapters |
| `src/` and `tools/` | Validated intake, review, compilation and publication commands |
| `apps/workbook/` | One interface with public and review-enabled capabilities |
| `fixtures/` and `tests/` | Lawful training example and reproducibility checks |
| `audit/` and `publication/` | Unresolved holds, provenance and release manifests |

Every workflow stage must state its inputs, outputs, permitted writes, checks, human decisions, retry/stop conditions and an example run. Record source locators, instruction/model versions and review history. Model output is a proposal; only validated registration enters the records.

AI authors T3/T6 scientific proposals from pinned definitions and evidence snapshots. The [synthesis workflow](workflows/synthesis/README.md) validates exact scientific acceptance and packages current accepted outputs; runtime reads them without re-rating. Historical rows remain historical. Human review, source credibility and runtime readiness are separate judgements.

Keep source PDFs, restricted content, credentials, local decisions and recovery backups in approved external or ignored storage. Preserve stable source/evidence IDs, soft deletions and audit events. Public workbook builds use publication-approved material and expose no review submission route.

## Licence

Code and data carry different licences.

| What | Licence | Full text |
|---|---|---|
| Code and its documentation: every program file (`.py`), the `workflows/`, `examples/`, `skills/` and `rulesets/` folders, the handbook, and anything not listed in the rows below | MIT | [LICENSE](LICENSE) |
| The `engine/` folder, as a whole, as received from its upstream repository | MIT | [engine/LICENSE](engine/LICENSE) |
| Data: the evidence records and compiled tables (CSV and JSON files, and the workbook) in `registers/`, `publication/`, `configuration/`, `operations/`, `suitability/`, `t4/` and `weights/` | Creative Commons Attribution 4.0 International (CC BY 4.0) | [LICENSE-DATA](LICENSE-DATA) |

Data copyright (c) 2026 International Center for Tropical Agriculture (CIAT). To reuse the data, credit "RuralScan evidence base, International Center for Tropical Agriculture (CIAT)", link to this repository, name the commit or release you used, and say if you changed anything.

Neither licence covers other people's work. Passages quoted from a source, the page images in `publication/source-previews/` and source titles stay under the terms of their publishers. They are included so that each record can be checked against its source.
