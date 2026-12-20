# fr_t3_planting_drought_20261220

> **Provenance.** Tracked copy of the discovery agent's report (`pipeline/staging/discovery/`, gitignored). Run `fr_t3_planting_drought_20261220_updated_lit`, ruleset **v1.8.1**, actual family `forest_restoration__active_planting`. Registered by `scripts/register-discovery.py` on 2026-12-20: candidates → `pipeline/acquisition_queue.csv` (status `pending`), SRCH rows `fr_t3_planting_drought_20261220_updated_lit`, ledger per `--ledger`.


Check whether drought during establishment can cause severe losses of planted forest trees. Distinguish seasonal stress, water treatments and observed mortality from damage attributable to drought.

forest_restoration / forest_restoration__active_planting / T3 / updated_lit
Search closed 2026-12-20 · discovery v1.8.1. Searched by Codex. Screened by Codex GPT-6, discovery 1.9.1, inclusion 1.1.0.

## Verbatim queries

seed.json — OpenAlex (2026-12-20): Addressing post-transplant summer water stress
cal.json — OpenAlex (2026-12-20): Restoring bigcone Douglas-fir
mad.json — OpenAlex (2026-12-20): Assaying techniques to improve dry season plantings
oak.json — OpenAlex (2026-12-20): summer irrigation reforestation
trop.json — OpenAlex (2026-12-20): seedling survival tropical dry forest restoration

## Coverage

Targeted follow-up to the earlier review. Five English title searches in OpenAlex using seed titles and broader terms. The retrieval caps for each query are recorded separately. Counts cover only these captures.
OpenAlex: Title search, first page in provider order, at most 3 records.
OpenAlex: Title search, first page in provider order, at most 2 records.
OpenAlex: Title search, first page in provider order, at most 2 records.
OpenAlex: Title search, first page in provider order, at most 5 records.
OpenAlex: Title search, first page in provider order, at most 5 records.
Inclusion: Primary field studies of planted forest trees with survival or mortality outcomes under drought or seasonal water limitation. Retain contrary results. Verify restoration purpose, ecological context, exposure and species before use. Exclude nursery-only trials and production-only plantations.
Stop: Four geographically distinct field studies were identified for acquisition and assessment. This is a targeted sample without a saturation claim.
Omissions: No repeat stocktake, grey literature, tool search, Lens or AGRIS. No dedicated French, Spanish or Portuguese search. Web lookups used to locate titles and accessible editions are outside the OpenAlex counts.

Observed 4 distinct records; screened 4; included 4 before queue deduplication.

## Screening decisions

openalex_w1995284383 · Addressing post-transplant summer water stress in Pinus pinea and Quercus ilex seedlings · https://doi.org/10.3832/ifor1256-007 · include · Spain. A post-fire trial compared stone pine and holm oak survival after planting, with summer watering and mulch treatments during severe drought. Check survival before treatment and at year end. · Pardos and colleagues, central Spain, 2011. Count species and treatment arms as one experiment. · Direct field comparison in a peer-reviewed 2015 study. Treatments and timing are documented, but water was applied after losses had begun. One burn site and two species limit transfer. A useful field test rather than a general failure rate. Independent location within this selection. No landmark status assumed. Competing interests require source review. · medium · Direct field comparison in a peer-reviewed 2015 study. Treatments and timing are documented, but water was applied after losses had begun. One burn site and two species limit transfer. A useful field test rather than a general failure rate.
openalex_w4312224030 · Restoring bigcone Douglas-fir post-fire in drought-stricken Southern California: Assessing the effects of site choice and outplanting strategies · https://doi.org/10.3389/ffgc.2022.995487 · include · California. A post-fire bigcone Douglas-fir planting trial tracked losses across dry seasons and tested supplemental water. Retain the unexpected watering result and differences among microsites. · Runte and colleagues, southern California. All microsites belong to the same study. · Peer-reviewed 2022 field study with repeated observations and treatment comparisons. One endemic species, post-fire conditions and watering schedule limit transfer. The timing of mortality alone cannot isolate drought. Independent location within this selection. No landmark status assumed. Competing interests require source review. · medium · Peer-reviewed 2022 field study with repeated observations and treatment comparisons. One endemic species, post-fire conditions and watering schedule limit transfer. The timing of mortality alone cannot isolate drought.
openalex_w4225277836 · Assaying techniques to improve dry season plantings in eastern Madagascar · https://doi.org/10.1111/rec.13715 · include · Madagascar. A field experiment with 17 native tree species tested shade, soil and water treatments during dry-season restoration. Separate early transplant shock from later drought losses. · Logan and colleagues, eastern Madagascar. Treat the nine interventions as one trial. · Peer-reviewed 2022 field experiment. Multiple species and treatments improve practical relevance in tropical restoration, but the design covers one season. Verify timing and allocation in the full text before using estimates. Independent location within this selection. No landmark status assumed. Competing interests require source review. · medium · Peer-reviewed 2022 field experiment. Multiple species and treatments improve practical relevance in tropical restoration, but the design covers one season. Verify timing and allocation in the full text before using estimates.
openalex_w1506958509 · Seedling Survival and Growth of Tree Species: Site Condition and Seasonality in Tropical Dry Forest Restoration · https://doi.org/10.17129/botsci.395 · include · Mexico. Native tree seedlings planted at four sites in tropical dry forest were followed across wet and dry seasons. Check how species and woody cover modify survival. · Veracruz trial. Count repeated surveys of the same planted cohort once. · Peer-reviewed 2012 field study with repeated surveys across four sites. Season and vegetation vary together. No isolated drought treatment or universal severity estimate. Useful for testing transfer to tropical dry forest. Independent location within this selection. No landmark status assumed. Competing interests require source review. · medium · Peer-reviewed 2012 field study with repeated surveys across four sites. Season and vegetation vary together. No isolated drought treatment or universal severity estimate. Useful for testing transfer to tropical dry forest.

Scope and capture SHA-256: `ca7ca62291d5bb6781b948fa4a562854f6d0597122057a2dffe008b35a764f20`
