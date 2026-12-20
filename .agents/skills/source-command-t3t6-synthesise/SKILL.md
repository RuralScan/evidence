---
name: source-command-t3t6-synthesise
description: Author AI-led T3 hazard and T6 scorecard scientific synthesis proposals from reviewed evidence, validate them, and package exact scientifically accepted outputs.
---

# AI-led effect synthesis — v2.1.0

AI performs scientific synthesis. Code validates, packages and reads accepted values.
Do not run the retired `synthesise-t3t6.py`, `t3t6_build`, `cell_synthesis` or T4
synthesis engine. Do not use historical fixed weights, rank medians, family maxima,
confidence matrices or equal-weight fallbacks as automatic decision rules.

Work in RuralScan/evidence. Read `workflows/synthesis/README.md` and its pinned
`contract.json`. Method authority: decision `t3t6_agent_synthesis` in RuralScan/method,
recorded in method issue #85. This workflow covers T3/T6 only; T6E remains historical.

## Prepare and reason

1. Establish the authorised practice, table and cells. Use `run.py prepare` to create
   the unscored input packet and skill snapshot. Do not edit those generated snapshots.
2. Read the relevant evidence passages, source identity and applied review history.
   Open original sources where needed to resolve meaning; flag unavailable material.
   Account for every candidate in the broad practice packet: include, exclude,
   context or hold, with reason and originating study/dataset/review lineage.
3. Assess relevance, outcome routing, comparators, context, units/denominators,
   duration, hazard severity, independence and overlapping reviews. Separate
   livelihood mitigation from asset damage. Do not treat quotation count as support.
   Crosswalks and bands provide definitions/context, not a scientific verdict.
4. Author the scientific judgments: direction, strength, evidence level, agreement,
   confidence, family/context scope, time scale, applicability, uncertainty and
   optional numerical summaries. Explain each and test plausible alternative
   interpretations. Confidence is a justified qualitative judgment, not probability
   or an automatic matrix result. Keep conflicting signs visible. Missing evidence
   is data deficiency with blank classes; genuine nulls need evidence.
5. Use practice-level effects reported for species where justified; do not apply T4's
   species-envelope exclusion to effects. Exclude qualitative-only families from
   landscape outputs. T6 links only to T5 priorities; costs belong to T6E.
6. Pool numbers only with compatible measures and independent origins. Record
   conversions, source overlap and limitations. Two named origins are a validation
   floor, not proof of comparability. Never invent a magnitude or scientific weight.
   If authoring asset weights, justify all six core hazards and a complete sum of one.

## Rating scope

Check these [method decisions](https://github.com/RuralScan/method/blob/3a4fa5a55ba58262524d9b8d927b39176d7c6451/handbook/t3-t6-rating-scope.md)
before proposing or revising a matching judgement. They qualify provisional ratings.
They do not supply evidence, release holds or authorise a replacement. Verify the
scope against eligible claims and explain disagreement in the comparison. Never
force a rating to match a starting weight.

### T3 project risk

Assess damage severity at the stated exposure. Record observed failure frequency
separately. Ungraded settings retain standard screening. Sensitivity affects warnings
and creates no automatic exclusion.

- **Forest restoration · fire.** High sensitivity, low confidence during establishment. Leave mature forest ungraded.
- **Forest restoration · drought and heat.** Leave active planting ungraded. It does not inherit the general forest grades.
- **Mangrove restoration · coastal flooding.** High sensitivity, medium confidence during establishment on exposed or eroding shores, or when storm surge causes prolonged ponding. Leave other settings ungraded.
- **Runoff harvesting · flooding.** High sensitivity, medium confidence for check dams and small earth dams in major floods. Assess gradual sedimentation separately.
- **Peatland restoration · fire.** High sensitivity, medium confidence for degraded or inadequately rewetted tropical peatlands. Leave other settings ungraded.
- **Peatland restoration · flooding.** One moderate warning for tropical peat, covering damage to canal blocks and loss of planted seedlings.

### T6 benefits

Retain strong positive within these limits where supported. The provisional starting
weight is 3 for each, with medium confidence for natural regeneration and biodiversity,
forest restoration carbon, mangrove restoration carbon and water-harvesting erosion control,
and high confidence for the other four. Keep this convention separate from scientific
asset weights. Ungraded benefits receive no automatic weight. Never enter a measured
zero for missing evidence.

- **Agroforestry · carbon.** Existing cropland only. Assess pasture separately. Exclude forest conversion from carbon benefit claims.
- **Forest restoration · carbon.** Degraded former forest on mineral soils. Flag carbon-rich soils and assess other land histories separately.
- **Natural forest regeneration · biodiversity.** Passive regeneration where native trees can recover and seed sources remain accessible. Assess severely isolated or degraded sites separately.
- **Mangrove restoration · carbon.** Former mangrove habitat where tidal flow can be restored. Assess new establishment elsewhere separately.
- **Mangroves · cyclone protection.** Established mangrove belts. Allow for a delay before new restoration provides protection.
- **Riparian buffers · water quality.** Runoff passes through buffer vegetation. Flag bypass through drainage channels or pipes.
- **Water harvesting · erosion control.** Well-sited, maintained terraces and bunds that retain water for use. Qualify the benefit by maintenance and siting. Flag downstream erosion from damage or poorly sited check dams.
- **Peatland rewetting · carbon.** Long-term benefit of rewetting drained peat compared with continued drainage. Distinguish avoided carbon loss from new storage and flag methane-related delays. Keep the broader wetland rating separate.

### Carry the limit into the output

State the applicable family, setting and time horizon in the existing scope and
rationale. Include one short, plain-language qualification with the rating. Keep
material warnings visible and leave detailed evidence and assumptions in technical
fields. Use existing reliable data and rules only. Otherwise flag the assumption
for local verification in Module 6. Do not invent thresholds, maps or required inputs.

For provisional runtime rows, put the qualification in `reason`. If a family or
practice key would apply a rating too broadly, report the mismatch for review.
Prose cannot enforce a condition. Do not invent a family, assign a fallback grade
or claim the calculation enforces the limit.

## Author the proposal

Use `rows.csv` as source of truth with exact contract columns. Complete `proposal.json`:
actual model identity (never invent a precise version), prompt, settings or “not exposed”,
skill version, all required reasoning, candidate dispositions and before/after comparison.
Set `replaces` to each previous row's `replacement_digest`; include scientific rationale
in every row's `justification.rationale`. An explicit withdrawal has no output rows.
Record the final CSV hash. Do not edit generated analytical JSON directly.

Validate against current inputs and prior rows, stage under a new immutable ID, commit
and present the exact proposal hash/revision and scientific comparison for review.
A passing validator is not scientific approval. Do not fabricate reviewer receipts,
accept your own proposal as a human, or treat approval of this software as approval of
scientific rows. Use an already-authorised exact scientific decision when available;
otherwise obtain that decision for the concrete completed proposal.

## Accept, package and run

Follow the documented human receipt format and `decision` command. Acceptance is
separate from individual evidence review. Code authenticates the original reviewer
receipt and binds it to exact committed proposal bytes. A new scientific judgment,
wording change, changed evidence or reopened review needs a new proposal; holds block
publication. Replays preserve accepted values without scientific recalculation.

Package only current accepted outputs. Pin the manifest hash independently in the
consumer and use runtime's `AcceptedEffects` reader. Explicitly report missing accepted
cells; never fill them from historical rows. Preserve withdrawal provenance. Report
which proposals are accepted, stale or held and what remains historical.


## Current practice and NbS inclusion

Before candidate admission or reuse of old approvals, read `handbook/nbs-inclusion.md`
and run `workflows/inclusion/check.py` on the private assessment. Inspect the authorised
catalogue's general and practice-specific criteria and the actual source. Keep practice
fit separate from NbS fit and analytical-role fit. Strongly demonstrated water harvesting may be primary or secondary; weak
secondary benefits cannot qualify. Unclear demonstration stays held. Carry exclusions, unresolved holds and
conditional scope into candidate dispositions; do not silently reroute or rehabilitate
previously rejected records. A conditional scoping decision does not approve numerical
mappings or effects. Record addendum `nbs-inclusion-1.1.0` and its hash with the actual
skill version. Preserve restricted materials privately and retain the existing exact
human-acceptance workflow. This procedural gate does not itself change accepted rows.
