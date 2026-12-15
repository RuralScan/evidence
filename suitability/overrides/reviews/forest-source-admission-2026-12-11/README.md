# Forest moisture sources: bibliographic admission

This change proposes formal registration of two verified publications supporting
the [pending forest and woodland climate proposal](https://github.com/RuralScan/evidence/pull/184).
The source records become official only after this protected register PR merges.
Registration is separate from claim admission, human evidence review and numerical
relationship approval. **The relationship remains pending and inactive.**

| Source | Verified edition and locator | Permitted interpretation | Remaining restriction |
|---|---|---|---|
| `fr_bastin_dryland_forest_2017` — Bastin et al. (2017), *The extent of forest in dryland biomes*, Science | [Accepted manuscript](https://eprints.whiterose.ac.uk/id/eprint/115833/1/ScienceGDAmainarticleaccepted.pdf); PDF p6 lines 82–92; pp8–9; p11 Table 1 | Global dryland forest occurrence and classification context | Observational inventory; intervention-claim inclusion remains held. It does not establish naturalness, water subsidies, restoration outcomes or membership anchors. |
| `fr_mesasierra_dryforest_restoration_2024` — Mesa-Sierra et al. (2025), *Restoration of tropical dry forest: an analysis of constraints and successes across a highly threatened biome*, Frontiers in Environmental Science | [Published PDF](https://www.frontiersin.org/journals/environmental-science/articles/10.3389/fenvs.2024.1458613/pdf); pp1–3, 7–11 | Native dry-forest restoration scope, mechanism and variability of outcomes | Conditional native-ecosystem recovery scope; mixed practices cannot all be treated as eligible NbS. No annual-aridity-index calibration. ID retains DOI-year suffix; authoritative citation year is 2025. |

Both enter SRC with `extraction_status=pending`, medium question-specific benchmark
tier and a team-library locator. Neither is signed off. No EV row, review vote,
accepted mapping, ecosystem binding or runtime setting is added or changed.
Existing FAO dryland restoration guidance remains separately registered; this
submission does not duplicate it.

## Evidence boundaries

The source inventory's forest/dryland definitions and historical observational
scope limit ecological interpretation. Forest-area fractions are not restoration
success probabilities, and mapped forest occurrence does not authorise expansion
into native open ecosystems. A proposed score is also not a canopy-cover target.

The review's native-restoration component carries baseline, no-conversion,
biodiversity and ecosystem-function conditions. Inclusion does not certify each
site, release unrelated intervention types or approve a universal response.

The pending curve remains `S(AI) = AI² / (AI² + 0.01)`, with 20/80 memberships at
AI 0.05/0.20. Its numerical memberships are analyst-authored scoping conventions,
not measured restoration-success probabilities. Neither bibliographic admission
nor a software merge constitutes approval of that relationship.

## Acquisition and registration audit

The DOI/title pairs were reverified through the acquisition workflow against the
actual PDFs. Exact bytes also match copies in the synchronized team-library folder.
Remote SharePoint synchronization was not independently verified.

| Source | PDF SHA-256 | SRC library locator |
|---|---|---|
| Bastin | `01bfb2be7941001e70714a84fd33ed2b7f593bd74d0aebb8b5e7cf20a274d939` | `library/2_ForestRestoration/tree_climate_review/fr_bastin_dryland_forest_2017.pdf` |
| Mesa-Sierra | `214c5df09f78cc4b7bb427d1bade8086f46cb638c2181e442bb5598b064fb4c9` | `library/2_ForestRestoration/tree_climate_review/fr_mesasierra_dryforest_restoration_2024.pdf` |

One bounded title-specific discovery operation and two source operations are
applied atomically through the existing protected writer functions, in CI replay
order. Register rows are generated, not edited by hand. The two-publication
capture is an admission follow-up, not the full earlier search result set or a
claim of search saturation. No progress-ledger stages are restamped. Restricted
definition assessments and PDFs remain outside public Git.

Public operation records:

- [Targeted discovery](../../../../operations/discovery-forest_moisture_source_admission_20261211-384107e176120ff9.json)
- [Bastin source admission](../../../../operations/source-fr_bastin_dryland_forest_2017.json)
- [Mesa-Sierra source admission](../../../../operations/source-fr_mesasierra_dryforest_restoration_2024.json)

## Dashboard status wording

Before merge: **Source-registration PR prepared; verified PDFs acquired; no claim
approval.** After the register merge is verified: **Sources registered; extraction
pending; no claim approval.** In both cases: **Relationship pending approval;
inactive.** Preserve the earlier no-curve worksheet as history and present the new
numerical proposal with its mechanism, source locators, analytical conventions
and independent ecosystem safeguards.
