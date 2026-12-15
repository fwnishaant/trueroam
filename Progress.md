# Progress

**Now:** Phase 1 review fixes are done. Waiting for the climate download and the owner's API keys.

## Log
- **2026-12-15:** Design approved. Phase 1 plan approved. Project moved to drive D.

- **2026-12-15:** 2,680 guides and 35,659 listings stored for Japan, Thailand and India. Spot check: 30 of 30 values match their source.
- **2026-12-16:** The independent review and audit found 17 problems. All fixed, and guides reloaded: 2,686 guides and 35,730 listings. New spot check: 30 of 30 saved listing details match.

## Mistakes found and fixed
- **2026-12-15, Wikidata IDs missing for every place.** The reader expected a different file layout, and the test used the same wrong layout. Found by checking the real database. The test now copies the real layout, and `tra ingest guides` prints the count.
- **2026-12-15, misleading emergency number.** Wikidata describes Japan's 119 as fire only, but it is also the ambulance number, and it omits Thailand's tourist police. Emergency numbers now come from official pages in `config/fact_overrides.yaml`.
- **2026-12-16, data lost without a warning.** About 11,600 directions, 11,800 other names, 63 tables and parts of region lists were not saved. The spot check scored 30 of 30 anyway, because it only looked at saved values. Everything is now saved or counted in the coverage report.
- **2026-12-16, six Indian guides missing.** Malda, Gour, Pandua, Kakdwip, Jaynagar Majilpur and Palnadu had unclear or broken parent links. All are now loaded, and unclear links are reported.
- **2026-12-16, a wrong number.** "3 to 4 ft" was saved as "3 ft" in the Varanasi guide.

## Known small gaps
- Dates of 12 festival entries, fax numbers and image names are not saved.
- Climate charts and exchange-rate boxes inside guides are not saved.
- A few map positions are wrong in Wikivoyage itself.
