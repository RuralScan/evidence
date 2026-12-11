# Forest and woodland restoration: proposed global moisture fallback

**Recommended for review:** use annual aridity index `AI = precipitation / reference
evapotranspiration` with the smooth membership

```text
moisture_support = AI² / (AI² + 0.1²)
```

This is exactly the supported log-logistic function with **20/80 anchors at AI
0.05/0.20**. Zero maps to zero; positive inputs retain a nonzero dry tail. Missing is
unknown. There is **no new hard aridity cutoff**. Scores express decreasing broad
moisture hostility, not restoration success, expected canopy cover or eligible area.

**Pending scientific approval; `activate=false`.** This advances the earlier
[calibration-held worksheet](../forest-restoration-2026-12-11/README.md) to an explicit
planning-convention proposal. It does not turn a climate classification into an
empirically calibrated restoration response. The historical worksheet is preserved.

The authoritative record is in the [append-only forest catalogue](../../catalogues/forest-restoration-2026-12-11/overrides.csv); the
[generated combined climate candidate](../../candidates/forest_restoration__native_forest_woodland__climate_fallback_v1.json)
is reproducible in the existing reference evaluator. It is visible to T4 synthesis
preparation as a pending candidate. No accepted mapping or runtime setting changes.
The original catalogue and candidate bytes remain unchanged. The reader combines
catalogue additions and fingerprints every applicable file; scientific-history protection
remains in place.

## Why this recommendation

The target is recovery of an ecologically appropriate native forest or woodland,
including naturally open dry formations. It is not rapid biomass production,
closed-canopy humid forest, sparse trees on farmland, or expansion of trees into a
natural open ecosystem. That distinction resolves the main transfer problem.

1. **Do not require humid conditions.** The global dryland inventory of
   [Bastin et al. (2017)](https://eprints.whiterose.ac.uk/id/eprint/115833/1/ScienceGDAmainarticleaccepted.pdf)
   reports 71 Mha of forest in the arid zone, including 50 Mha of open forest,
   and 440 Mha in the semiarid zone. It also reports 3 Mha in the hyperarid zone.
   Its classifications use AI 0.05 and 0.20 as boundaries. These observations rule
   against treating all drylands or arid land as incapable of supporting forest;
   they do not establish restoration success or the origin of local water supplies.
2. **Dry forest recovery is a legitimate objective.**
   [FAO Forestry Paper 175](https://www.fao.org/3/i5036e/i5036e.pdf), sections 2.1–2.3,
   describes water limitation alongside the ecological and livelihood value of
   dryland forest and woodland restoration. It does not supply a universal numerical
   response curve. Baseline ecosystem and restoration method still matter.
3. **Do not turn the score into a survival model.**
   [Mesa-Sierra et al. (2025)](https://www.frontiersin.org/journals/environmental-science/articles/10.3389/fenvs.2024.1458613/pdf)
   reviews 187 dry-forest restoration studies; 64 had control/reference comparisons.
   Native planting performance varies, and management affects establishment.
   The review supports dry-forest restoration scope and cautions against interpreting
   one annual moisture number as a probability of successful restoration.

Water supply relative to evaporative demand constrains recruitment and sustained
woody growth. Drought-deciduous strategies, lower canopy density and different
rooting strategies allow dry forest and woodland to function where a humid-forest
benchmark would penalise them heavily. Annual AI is an economical global demand-adjusted
indicator for that broad limitation. It does not resolve seasonality, roots, soil
water storage, flooding, fog or groundwater; those limitations are explicit rather
than becoming an elaborate site model.

### Evidence versus analyst choices

| Element | Basis |
|---|---|
| Moisture supply/demand mechanism | Literature-supported; annual AI is a proxy. |
| Include dry forests and open woodlands | Forest inventory and restoration guidance. |
| AI 0.05/0.20 | Established aridity-zone boundaries used in the forest inventory; not measured forest thresholds. |
| Assign membership 0.20/0.80 to those boundaries | **Analyst planning convention**, submitted for approval. |
| Smooth log-logistic shape, midpoint 0.10, exponent 2 | Mathematical consequence of that authored 20/80 convention; not a fitted response. |
| Same broad moisture screen for planting and forest regeneration | Pending scoping choice; no claim of equal establishment success. |
| No hard dry exclusion | Avoid declaring all naturally supported dry formations impossible; retain severe dry penalty and conditional water pathways. |
| Minimum with cold support | Pending non-compensation convention; not a physiological interaction model. |

The inventory describes where forests occur, including effects of history, land use
and water subsidies. Forest-area shares must **not** be fitted or rescaled into
restoration probabilities. The four inventory strata are not four independent
experiments. FAO guidance and the FAO-led inventory also share dryland framing;
their agreement is not independent validation of the authored anchors.

This closes the gap in forest-specific scope and provides an evidence-informed
global convention ready for review. It does **not** close an empirical calibration
gap for a universal forest-establishment probability; no such fit is claimed or
required for this proposed scoping interpretation.

## Values and alternatives

![Proposed moisture curve and sensitivity choices](moisture-curve.png)

[Vector chart](moisture-curve.svg) · [generated curve values](curve-values.csv) ·
[authoritative sensitivity choices](review-choices.csv)

| AI | Proposed moisture support | Scoping interpretation |
|---:|---:|---|
| 0.01 | 0.010 | Very strong broad moisture limitation. |
| 0.03 | 0.083 | Strong limitation; tail retained. |
| 0.05 | 0.200 | Lower authored anchor; not a failure boundary. |
| 0.10 | 0.500 | Midpoint of the planning convention. |
| 0.20 | 0.800 | Dry woodland/forest recovery not heavily penalised for being dry. |
| 0.30 | 0.900 | Weak limitation from annual moisture balance alone. |
| 0.50 | 0.962 | Little annual-moisture penalty; other constraints remain. |
| 0.65 | 0.977 | No special discontinuity at the dryland boundary. |

Sensitivity variants use 20/80 pairs **0.03/0.20** and **0.10/0.30**. These are
alternative analyst choices, not confidence intervals or separately recommended
rules. The pending planted-agroforestry pair 0.20/0.46 is included only as a
comparison: at AI 0.20 it scores 0.20, whereas this proposal scores 0.80. The
difference reflects the broader native forest/woodland target, not new evidence
that one practice is four times more likely to succeed.

The more permissive alternative weakens the dry penalty; the stricter one penalises
arid native woodland more strongly. The recommended middle convention anchors the
transition across the arid class, preserves the dry tail and avoids making humid
forest productivity the default. Reviewers must approve that trade-off explicitly.

## Combined rule and scope

```text
climate_support = min(moisture_support, cold_support)
cold_support = min(thermal_mean_support, thermal_duration_support)
```

Retain the existing pending cold definition and 20/80 anchors (3/10°C; 30/130
temperature-qualified days), its separate strict lower screens, and its documented
temperature-only proxy limitations. Warmth cannot compensate for aridity; water
cannot compensate for known severe cold. No extra combined cutoff or weight is
invented. This is the complete proposed climate component, not whole suitability.

Scope is the existing three forest-restoration families: reforestation/enrichment
planting; assisted natural regeneration; passive regeneration/secondary succession.
The target is persistent upright native trees with ecosystem-appropriate structure.
No automatic transfer to afforestation, plantations, protection/CBFM, farmland FMNR
or native shrub/krummholz restoration. Dry forest or woodland does not have to become
closed forest, and the inventory's canopy definition is not adopted as a new mask.

Use matching accepted context evidence first. An accepted transferable global
relationship also precedes this fallback. The fallback is proposed only when the
evidence domain does not match the selected context. Missing input, unknown context,
scientific hold or conflicting mappings is not an automatic fallback trigger.
The current evaluator does not implement this selection policy.

The previous **independent ecosystem safeguard** remains mandatory: credible native
restoration baseline; no conversion of natural grassland/savanna/shrubland/tundra;
no native-forest replacement by plantation. Naturally open woodland recovery retains
its mosaic and ecological function. A high climate score never authorises canopy
closure or woody encroachment. Unknown baseline stays unresolved. Appropriate
forested-wetland recovery is not excluded merely for being wetland.

Mapped water-subsidised systems remain **conditional and unscored** under the existing
profile policy, pending their appropriate context relationship. No automatic river
buffer, irrigation pass or groundwater rescue. Rainfed climatic support cannot be
used to reject protection of existing forests. Serious occurrence/proxy conflicts
trigger a data or context check, not erasure of the observed ecosystem.

## Binding, source handling and checks

Proposed binding reuses Global-AI v3 annual 1970–2000, `P/ET0`, source scale factor
0.0001 with mask retained; the candidate pins the existing release reference.
Historical studies use P/PET formulations. Their bands inform a broad convention,
not an exact fitted conversion across methods. Cold uses CHELSA v2.1 monthly
temperature 1981–2010. Mixed baselines and method differences remain visible.
No substitution of actual evapotranspiration for potential/reference demand.

Two new PDFs were downloaded and verified through the locked acquisition workflow:
DOI/title round trips and PDF identity passed. Bastin was recovered from White Rose
after the USDA URL refused a direct request; the acquired edition is an accepted
manuscript. Mesa-Sierra was acquired from its publisher. Its publication year is
**2025**, although its DOI and provisional source ID contain 2024. Both were copied
with matching checksums to the synced team-library folder; remote sync was not
verified. [Source audit](source-audit.csv) records public identities and hashes.
These sources are not yet registered or admitted as reviewed EV in this proposal.
Bastin remains context-only; it is not rehabilitated into an intervention claim.
FAO is an existing registered team-library source. Current inclusion conditions
remain private; no restricted definitions are published.

[Observed inventory strata](observed-dryland-forest.csv) were transcribed from
Bastin's Table 1 and checked against its rendered page. These are published summary
observations, not a newly ingested spatial dataset or restoration-opportunity areas.
[Search and screening scope](search-review.md) records the bounded search and
omissions. No formal extraction sweep, register progress stamp or source acceptance
is claimed.

Reference checks cover exact anchors, dry tails, zero/missing/invalid inputs, cold
precedence, conditional water, scope rejection, and absent/unknown independent host
gates. Synthetic host states test the interface; they do not validate an ecosystem
map. Literature contradiction checks reject a blanket AI 0.65 exclusion, a
closed-canopy requirement and use of inventory area as restoration suitability.
They do not independently validate numerical membership magnitudes.

## Minimum decisions before approval

1. Approve this as an **evidence-informed scoping convention**, including 0.05/0.20,
   dry tail, shared forest pathways and no hard dry cutoff. If empirical success
   calibration is required instead, the gap is still open.
2. Complete source/claim admission and review; adopt exact quantity/data bindings
   and existing cold transfer. Bibliographic verification is not scientific approval.
3. Adopt context precedence, independent ecosystem/host gates, unknown/conditional
   handling and exact replacement fingerprints before any live opportunity surface.

No species selection, soil-water simulation, stand-density prescription or site
survival model is required to review this global screen. Those belong downstream.

## Dashboard update

Replace the current **moisture: no proposed function** summary with **proposed
0.05/0.20 convention — pending approval** and link the earlier held worksheet as
history. Show the formula and curve, values above, source/analyst distinction,
dry-forest/woodland scope and sensitivity alternatives. Keep the ecosystem safeguard
card's prior planting decision separate from its pending spatial implementation.
Show **not active**, source/claim-admission status and no implied eligible hectares.
The new combined candidate is now in the authoritative catalogue; no cold-only
output is presented as complete climate suitability.

## Reproduce

```sh
python3 workflows/t4_synthesis/override_candidates.py --check
python3 workflows/t4_synthesis/profiles_cli.py validate suitability/overrides/candidates
python3 -m unittest discover -s workflows/t4_synthesis -p test_forest_moisture.py
python3 workflows/t4_synthesis/profiles_cli.py evaluate \
  suitability/overrides/candidates/forest_restoration__native_forest_woodland__climate_fallback_v1.json \
  --inputs suitability/overrides/examples/forest-native-dry-woodland.json
uv run --no-project --python 3.12 --with matplotlib python \
  suitability/overrides/reviews/forest-moisture-2026-12-11/build_curve.py
```

The plot builder reads anchors from configuration/CSV. Generated curves show only
the moisture component; cold or independent gates can lower or withhold the final
result. All examples and tests remain reference checks, not ecological validation.
The example uses **synthetic** AI 0.10 and monthly temperatures of 25°C. It returns
climate support 0.50 with unresolved host/legal gates and no area estimate; it is
not an observed restoration site or evidence that a particular woodland is eligible.
