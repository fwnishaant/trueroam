# Progress

**Now:** Phase 2 is built. Waiting for the owner to try it and approve Phase 3.

## Log
- **2026-12-15:** Design approved. Phase 1 plan approved. Project moved to drive D.

- **2026-12-15:** 2,680 guides and 35,659 listings stored for Japan, Thailand and India. Spot check: 30 of 30 values match their source.
- **2026-12-16:** The independent review and audit found 17 problems. All fixed, and guides reloaded: 2,686 guides and 35,730 listings. New spot check: 30 of 30 saved listing details match.
- **2026-12-16:** Climate saved for all 30 featured places. Agra was recalculated from Open-Meteo and all 12 months match.
- **2026-12-16:** Keys work. Models chosen after a ten-case test: [decision 001](docs/decisions/001-models-and-quotas.md).
- **2026-12-16:** The owner tried Phase 1 and approved it.
- **2026-12-16:** Local search works over 65,368 passages. Re-ranked search found 13 of 13 expected passages: [search scores](docs/reports/phase-2-search.md).
- **2026-12-16:** The owner approved the 20 development questions. The baseline was scored on them: [scores](docs/reports/phase-2-baseline.md) and [what reading them showed](docs/reports/phase-2-baseline-review.md).

## Mistakes found and fixed
- **2026-12-15, Wikidata IDs missing for every place.** The reader expected a different file layout, and the test used the same wrong layout. Found by checking the real database. The test now copies the real layout, and `tra ingest guides` prints the count.
- **2026-12-15, misleading emergency number.** Wikidata describes Japan's 119 as fire only, but it is also the ambulance number, and it omits Thailand's tourist police. Emergency numbers now come from official pages in `config/fact_overrides.yaml`.
- **2026-12-16, data lost without a warning.** About 11,600 directions, 11,800 other names, 63 tables and parts of region lists were not saved. The spot check scored 30 of 30 anyway, because it only looked at saved values. Everything is now saved or counted in the coverage report.
- **2026-12-16, six Indian guides missing.** Malda, Gour, Pandua, Kakdwip, Jaynagar Majilpur and Palnadu had unclear or broken parent links. All are now loaded, and unclear links are reported.
- **2026-12-16, a wrong number.** "3 to 4 ft" was saved as "3 ft" in the Varanasi guide.
- **2026-12-16, Ko Samui's weather was about 3 °C too cool.** The guide's position is 481 m up in the island's hills. It now uses the airport's position, from `config/climate_points.yaml`. The heights of the other 29 places were checked and look right.

## Known small gaps
- Dates of 12 festival entries, fax numbers and image names are not saved.
- Climate charts and exchange-rate boxes inside guides are not saved.
- A few map positions are wrong in Wikivoyage itself.
- Rainy days look too high in monsoon months, such as 31 for Mumbai in July. The averages match Open-Meteo, but its data comes from a weather model. Do not present them as exact counts.
- The ten model test cases are too easy to separate the best models.
- Weather and country facts are found only when a place name has its capital letter. The Phase 3 planner should fix this.
- The baseline is already strong on the 20 questions, so Phase 3 needs harder measures, such as citing official sites.
