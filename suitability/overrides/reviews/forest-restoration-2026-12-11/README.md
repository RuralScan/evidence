# Forest restoration: global fallback and ecosystem safeguard review

**Follow-up:** the [forest moisture review](../forest-moisture-2026-12-11/README.md)
now proposes a complete climate candidate with AI 0.05/0.20 moisture anchors. It
remains pending as an explicit planning convention. This earlier worksheet is
preserved as review history; its absence of a numerical moisture proposal is no
longer the latest proposal status. Ecosystem binding and prior safeguard decisions
retain the distinctions below.

**Recommendation:** transfer the cold-growth mechanism and submit its existing smooth
20/80 convention for forest-specific review. Do not copy either agroforestry moisture
curve into forest restoration. Preserve the adopted no-conversion principle and
review its spatial implementation and explicit application to regeneration.

**All three proposals are pending, `activate=false`. Nothing changes accepted T4,
source evidence, reviewer decisions or mapped hectares.** The planting no-conversion
principle was already adopted in the existing evidence review; its prior status is
not being reset. The new spatial representation and extension remain pending.

## Review inputs and boundaries

[proposed-overrides.csv](proposed-overrides.csv) is the authoritative review worksheet:
three records containing scope, trigger, relationship, mechanism, source claims,
analyst choices, evidence links, binding needs, replacement policy and approval gaps.
Array/object cells are JSON-encoded; `activate` is a JSON Boolean. This is a
**non-executable review format**, not a second accepted override register or an
accepted T4 proposal. No JSON mirror is maintained.

The existing typed profile format describes a complete climate profile and its
reference evaluator can label a passing result as rainfed opportunity. A cold-only
forest component with unresolved moisture and ecosystem gates must not receive that
label. Therefore these records are deliberately outside `overrides.csv` and
`candidates/`. Synthesis preparation does not discover them automatically: the
reviewer/dashboard must explicitly link this worksheet. Adoption requires the
existing protected per-family proposal route and a suitable component representation.

Review date: **11 December 2026**. Input revision:
`bfc3b68935067266d79f065c1cdf9549f00a9ce6` in RuralScan/evidence.
Used current synthesis skill **1.1.3**, discovery skill **1.9.1**, and inclusion
protocol **nbs-inclusion-1.1.0**. Six existing team-library PDFs were inspected,
including the rendered treeline table. [Evidence audit](evidence-audit.csv) records
source IDs, current row hashes, PDF hashes, passages and existing reviewed EV IDs.
This is a bounded transfer review, not a completed systematic search or extraction
sweep. No new sources or EV were registered and no search/extraction progress was
claimed. Background sources and counterexamples are not newly admitted forest
calibration evidence. Current inclusion checks and their conditions were retained
outside the public repository; no restricted catalogue material is reproduced here.

## When an override is warranted

The user's intended hierarchy is **applicable context evidence first; global fallback
only when evidence context does not match**. The proposed selection policy operates
per limiting process, not by replacing every climate variable together:

1. Use an accepted relationship whose family, ecosystem target, establishment
   pathway, environmental domain, measurement definition and spatial support match.
   Geographic proximity or the same country name alone does not establish fit.
2. Otherwise use an accepted relationship already demonstrated to generalise across
   the relevant domain. A standard physical relationship does not need an override
   merely because its supporting study has a location.
3. Only if neither exists, consider an explicitly approved global fallback. Record
   which contexts were considered and why they did not apply.

Missing climate data, unresolved context classification, conflicting equally specific
mappings, or an explicit scientific hold are **not** evidence-context mismatch and
must not silently trigger fallback. A valid local relationship is not discarded
because the fallback produces a more favourable score. Existing safeguards apply to
both local and fallback relationships.

This hierarchy is a **proposed method policy**, not implemented context resolution.
The current T4 contract keeps contexts separate and does not infer precedence.
Future replacement needs exact mapping IDs and scientific-content hashes. The
current recipe release contains no forest-restoration T4 rows; this is not absence
of forest evidence and does not authorise replacing historical review-queue rows.

## What transfers

| Component | Finding | Proposed action |
|---|---|---|
| Cold and thermal duration | Upright tree growth has a broadly shared thermal limitation. Fixed altitude is not portable across latitude, mountain climate and exposure. | Pending cold component for native forest recovery; retain explicit proxy and calibration caveats. |
| Annual moisture balance | Water supply relative to atmospheric demand is relevant; rainfall alone omits demand. | Keep candidate variable and mechanism. Hold numerical forest curve. |
| Planted agroforestry AI 0.20/0.46 | Anchors are a scoping transfer from general dryland transitions, not forest recovery calibration. | Do not inherit as a forest rule. |
| FMNR AI 0.03/0.20 and lower screen | Sparse persistent trees on farmland do not establish the climatic envelope for recovering forest or woodland structure. | Do not inherit for forest ANR/passive recovery. |
| Minimum of cold and moisture | Prevents one limiting process compensating for the other. | Reasonable pending combination convention once both compatible components exist; unknown moisture means unknown combined support. |
| Slope and soil relationships | Some physical mechanisms transfer, but endpoint and direction can depend on restoration pathway and purpose. | No blanket overrides. Check variable meaning and calibration before retaining or replacing each relationship. |

For example, steep terrain can increase erosion-control need while impeding planting
operations; those are different analytical roles. Observed planting slopes are not
cutoffs. Shallow soil may limit rooting, but texture/water-holding effects interact
with rainfall, drainage and target forest. Avoid treating increasing clay, soil
depth or slope as universally better/worse without the corresponding mechanism.

### Cold component proposed for review

Scope: **reforestation, enrichment planting, assisted natural regeneration, passive
natural regeneration and secondary succession**, targeting persistent upright native
forest/woodland. Afforestation requires separate ecological-baseline review; production
plantations, protection/CBFM, retained trees, native shrubland and krummholz restoration
do not inherit this candidate.

Let `T` be mean temperature over temperature-qualified days and `D` their annual
count. Reconstruct a 365-day periodic daily series from monthly mean air temperature;
count days at or above 0.9°C. The proposed cold score is:

```text
L(T) = 1 / (1 + exp[-ln(16) * (T - 6.5) / 7])
k    = ln(16) / ln(130 / 30)
G(D) = 1 / (1 + (sqrt(30 * 130) / D)^k), for D > 0
G(0) = 0
cold_support = min(L(T), G(D))
```

Thus `L(3)=0.2`, `L(10)=0.8`, `G(30)=0.2`, `G(130)=0.8`.
Separate proposed severe-cold screens are `T < 3°C` or `D < 30`; equality passes
those screens. Smooth component membership retains its tail. Complete zero thermal
days gives known severe cold and support zero; missing monthly data gives unknown.
No combined-score cutoff, weight, survival probability or hectare multiplier is set.

**Source versus convention:** [Paulsen and Körner (2014), Table 2 and Discussion](https://www.gmba.unibe.ch/unibe/portal/microsites/micro_gmba/content/e1594357/e1599410/e1599467/pane1599468/e1599482/KrnerandPaulsen._AlpineBotany_2014_eng.pdf)
describes coupled climate belts. The fitted TREELIM parameters are 0.9°C, 94 days
and 6.4°C, also summarised by [GMBA](https://www.gmba.unibe.ch/tools/definitions/treeline_definition/index_eng.html).
The 20/80 memberships, smooth shape, temperature-only reconstruction, minimum operator
and strict lower screens are analyst choices. Table 2's far-above-treeline code uses
**inclusive** lower boundaries; retaining equality here is a deliberate change.
Snow, moisture filtering, coarse mountain support and frost events prevent claiming
that this proxy reproduces TREELIM or predicts restoration success.

The proposed binding remains CHELSA v2.1 monthly mean 2-m air temperature,
1981–2010, decoded to °C. No fixed national elevation cutoff and no substituted
moisture-limited growing-season product. This only assesses cold hostility: high
membership does not mean that forests belong there, that water is adequate or that
restoration will succeed. A credible existing forest conflicting with the proxy
requires a data/support review; it is not grounds to reject forest protection.

### Moisture remains a calibration hold

[Zomer et al. (2008)](https://cgiarcsi.community/wp-content/uploads/2019/01/zomer-et-al-2008-a-spatial-analysis-of-global-land-suitability-for-clean-development-mechanism-affresotation-and-reforestation.pdf)
used AI 0.65 and 3,500 m in a historical Clean Development Mechanism carbon-project
screen. Its project objective and eligibility package do not define global ecological
forest-restoration limits. Preserve those reviewed context restrictions.

The registered Cao et al. (2011) review (PDF p5; see audit) supports the concern that
afforestation can exceed water supply, but supplies no universal ratio for the
proposed function. Berdugo's dryland transitions (cached manuscript pp3–8) do not
measure forest restoration establishment. A forest moisture score cannot be produced
by relabelling either source or the pending agroforestry curves.

Minimum calibration work before a numerical forest fallback is defensible:

- Define the target: native dry forest/woodland counts where appropriate; a few
  surviving trees or plantation yield are different endpoints.
- Obtain an independent multi-region forest-response calibration, or an explicitly
  justified broad envelope with uncertainty. Establish whether planting and forest
  regeneration can share it. Harmonise precipitation/PET versus precipitation/ET0.
- Check bounded counterexamples: native dry-forest recovery, failed dry planting,
  naturally open vegetation, and water-subsidised forest. Assess whether annual AI
  is adequate or seasonality changes the broad classification.
- Approve smooth anchors/tails and any separate exclusion as a transparent planning
  convention; bind data and test missing values. No full site-feasibility model is
  required. Current evidence cannot honestly close this calibration gap.

Until then, combined climate support remains unknown when no applicable moisture
rule exists. Known cold/ecosystem exclusions can still be reported. Unknown is not
zero, an automatic pass, or permission to omit moisture from opportunity accounting.

## Ecosystem safeguards

[ITTO (2020), GE17–GE20](https://www.itto.int/direct/topics/topics_pdf_download/topics_id=6511&no=1&disp=inline)
distinguishes forest recovery from conversion of native grasslands, savannas and
wetlands. GE20 also identifies woody encroachment following altered natural
disturbance as a concern. [IUCN's global FLR principles](https://iucn.org/our-work/topic/forests/forest-landscape-restoration)
support conserving existing natural ecosystems. These are ecological safeguards,
not legal protected-area masks or compensatory climate scores.

| Scoping situation | Proposed result |
|---|---|
| Native grassland, savanna, tundra or shrubland would be converted to forest | Exclude that conversion; low tree cover is not evidence of degradation. |
| Degraded former native forest now grass-covered | Can pass baseline gate with credible history and a compatible recovery action; do not exclude all grassland pixels. |
| Native forest would be cleared/replaced by plantation | Exclude that action from this restoration scope. Preserve plantation evidence in its separate family. |
| Enrichment retains indigenous vegetation and restores forest composition/function | Can pass this gate; high existing canopy does not automatically mean no restoration opportunity. |
| Forested wetland/peatland recovery maintains appropriate hydrology | Potentially in scope; do not exclude every wetland or treat drainage/tree planting as restoration. |
| Baseline, naturalness or action-induced conversion unresolved | Unknown; explicit follow-up and no automatic eligible hectares. |
| Afforestation on non-forest land | Conditional ecological review; no default eligibility from bare land, low productivity or a favourable climate score. |

Current observed ecosystem data plus credible ecosystem/land-use history are needed.
Neither a tree-cover-loss pixel nor a modelled potential-forest niche proves
degradation or restoration appropriateness. No global naturalness/degradation layer
or EO class crosswalk is adopted here. Existing indigenous vegetation must be
retained, rather than clearing it to meet a planting prescription.

Hydrological trade-offs, species/invasiveness, natural fire/grazing regimes and
retaining habitat mosaics remain visible scoping conditions. Established ecological
incompatibility excludes the harmful action. Unresolved design choices are routed to
M6; investment-addressable seed supply, rootstock, access, tenure and management
remain M2b/M6, not universal T4 absence masks. Legally binding exclusions stay
separate. Do not add overlapping planting and regeneration hectares together.

## Approval and dashboard handoff

The dashboard should show these three records within **Overrides → Forest
restoration**, with a direct link from the practice page and methods section:

1. **Cold — pending transfer review:** curve, mechanism, scope, source versus analyst
   choices; conspicuous **cold component only** label.
2. **Moisture — pending / calibration held:** why agroforestry/FMNR do not transfer,
   missing evidence and null function. No invented chart or default score.
3. **Ecosystem safeguard — principle already adopted for planting; spatial binding
   and regeneration extension pending:** show distinct decisions, state table and
   evidence. Never imply the prior safeguard was revoked or that a mask is active.

Each card needs evidence IDs, readable citations/links and locators; context fallback
trigger; proposed includes/replacements (currently none); binding and missing-data
behavior; approval gaps; and a separate runtime status of **not active**.
Explain that context-sensitive thresholds motivate overrides; valid transferable
slope/soil evidence need not be replaced.

Method integration should specify selection precedence and ambiguity handling,
component-versus-whole suitability, ecosystem gates independent of climate, separate
unknown/conditional areas, exact replacement fingerprints, and the unchanged human
acceptance route. Runtime implementation and scientific approval are separate future
steps. This review does not make a global forest-feasibility model.

### Required behavior examples for implementation review

These are proposed outcomes for a future selector/gate, not claims that a runtime
has passed them:

| Case | Required behavior |
|---|---|
| Applicable accepted local cold relationship exists | Use that relationship; do not apply cold fallback as a second penalty. |
| Cold evidence is from a demonstrably different ecological domain | Consider approved global cold fallback; retain local evidence and mismatch reason. |
| Context is unknown or equally specific mappings conflict | Hold selection; do not silently choose fallback. |
| Local relationship is held or rejected | Preserve hold/rejection; fallback requires a separate explicit reviewed decision, not an automatic escape. |
| Transferable soil relationship matches quantity and process | Keep it; no override merely because study originated elsewhere. |
| Warm climate, unknown forest moisture relationship | Cold component may score; combined climate and opportunity remain unresolved. |
| Severe cold, missing moisture | Report known cold exclusion and missing moisture separately. |
| Warm/wet native savanna facing forest expansion | Ecosystem safeguard excludes that action regardless of high climate score. |
| Former native forest now grass-covered | Assess history and action; grass-cover class alone cannot exclude it. |
| Naturally forested peatland recovery versus open peatland planting | Distinguish target ecosystem and hydrological change; no blanket wetland pass/exclusion. |
| Forest protection in a cold/dry pixel | Establishment candidate is out of scope; protect existing ecosystem, investigate climate-data mismatch separately. |

### Reproduce the bundle checks

From the evidence repository:

```sh
python3 suitability/overrides/reviews/forest-restoration-2026-12-11/check_review.py
python3 workflows/t4_synthesis/override_candidates.py --check
python3 workflows/t4_synthesis/profiles_cli.py validate suitability/overrides/candidates
python3 -m unittest discover -s workflows/t4_synthesis -p test_override_candidates.py
```

Checks cover current family/reference identity, inactive states, uncalibrated moisture,
exact reuse of the proposed cold convention and smooth anchor/tail arithmetic. They
do not validate ecological transfer, approve a mapping or test the unimplemented
context selector and ecosystem spatial binding.
