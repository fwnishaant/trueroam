# Phase 8: the 12 recorded answers of the demo

Recorded on 2026-12-26 with `tra record-demo`, the same agent as the local website. Each answer was read against the saved text of its sources on the same day. The official pages for the four current prices (Japan Rail Pass, Grand Palace, Victoria Memorial, Hiroshima pass) were also opened directly that day, and all four prices match.

**This is not a test.** We chose the questions to show each ability, and 11 of them are from the questions used for tuning. The scores are in [phase-7-scores.md](phase-7-scores.md).

| Question | What was found |
|---|---|
| Indian passport, warm and dry in December | Every number matches the stored weather. It does not name a best country: the reader has to compare. The visa claims were removed, because no recent official page gave them, and a warning says so |
| Phuket or Ko Samui in December | Right |
| Order of June rain: Goa, Mumbai, Kochi, Bengaluru | Right, worked out by code |
| Plugs and voltage, Japan and India | Right. The names of the plug types are technical (BS 546) |
| Mount Koya from Osaka or Kyoto | Right. Two sources for the bus: "just under 3 hours" and "about 160 minutes" |
| 7-day Japan Rail Pass | Right: ¥50,000 online on the official site. It says it three times, from three language versions of the page |
| Bangkok heat, Grand Palace, tourist police | Right |
| Victoria Memorial, Kolkata | Right: Rs. 500, closed on Mondays, 112 |
| Hiroshima and Miyajima pass | **One part is missing.** The writer gave ¥1,000 for the Miyajima guide, which says ¥900. The checker removed that claim, and the reader sees why under "Couldn't verify", but the answer itself does not give ¥900 |
| Ambulance in Thailand | Right: 1669 |
| Opening hours of an invented castle | Declined. It does not say that the castle does not exist |
| Best sea beach in Chiang Mai | Corrects the mistake: the city has no sea. Its sources are ordinary websites |

## What the first recording showed

- **The first question failed.** Weather is stored for places, and the plan asked for whole countries, so nothing was found. A country now gives the weather of its places with stored weather.
- **It then searched for visa rules, confirmed none and did not say so.** It now says that entry rules could not be confirmed. The question was asked again after each of these two fixes. Both fixes have a test.
- **One question was replaced.** The answer about January in Sapporo, Nikko, Hakone and Kanazawa had the right numbers, but spelled Nikko as "Nikco". It was not asked again until it looked right. The question about June rain took its place.
