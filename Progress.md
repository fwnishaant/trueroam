# Progress

**Now:** Phase 1 review. Waiting for the climate download and the owner's API keys.

## Log
- **2026-12-15:** Design approved. Phase 1 plan approved. Project moved to drive D.

- **2026-12-15:** 2,680 guides and 35,659 listings stored for Japan, Thailand and India. Spot check: 30 of 30 values match their source.

## Mistakes found and fixed
- **2026-12-15, Wikidata IDs missing for every place.** The reader expected a different file layout, and the test used the same wrong layout. Found by checking the real database. The test now copies the real layout, and `tra ingest guides` prints the count.
- **2026-12-15, misleading emergency number.** Wikidata describes Japan's 119 as fire only, but it is also the ambulance number, and it omits Thailand's tourist police. Emergency numbers now come from official pages in `config/fact_overrides.yaml`.
