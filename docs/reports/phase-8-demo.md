# Phase 8: the 12 recorded answers of the demo

Recorded on 2026-12-26 with `tra record-demo`, the same agent as the local website. The AI assistant that built the project read each answer against the saved text of its sources on the same day. A second AI reviewer, who had not seen the work, read 11 of the 12 too. The owner has not checked them. The official pages for the four current prices (Japan Rail Pass, Grand Palace, Victoria Memorial, Hiroshima pass) were also opened directly that day, and all four prices match.

**This is not a test.** We chose the questions to show each ability, and 11 of them are from the questions used for tuning. The scores are in [phase-7-scores.md](phase-7-scores.md).

| Question | What was found |
|---|---|
| Indian passport, warm and dry in December | Every number matches the stored weather. It does not name a best country: the reader has to compare. The visa claims were removed, because no recent official page gave them, and a warning says so |
| Phuket or Ko Samui in December | Right |
| Order of June rain: Goa, Mumbai, Kochi, Bengaluru | Right, worked out by code |
| Plugs and voltage, Japan and India | The voltages are right. The plug types are hard to use: they are technical names (BS 546), and one is only the title of a Wikipedia article ("AC power plugs and sockets: British and related types") |
| Train to Nikko, bus to Hakone | Right by the guides: 2 hours, and 2 hr 30 min. For the bus it also shows four other websites, which say from 2 to 2.5 hours, and marks the difference as disputed. The one with 2 hours means an earlier stop in Hakone (Sengoku), and the answer does not say so |
| 7-day Japan Rail Pass | Right: ¥50,000 online on the official site. It says it three times, from three language versions of the page. Under "Couldn't verify" stands ¥53,000 from October 2026, from the national tourism site: on the official page that is the price at an agency abroad |
| Bangkok heat, Grand Palace, tourist police | Right |
| Victoria Memorial, Kolkata | Right: Rs. 500, closed on Mondays, 112 |
| Hiroshima and Miyajima pass | **One part is missing.** The writer gave ¥1,000 for the Miyajima guide, which says ¥900. The checker removed that claim, and the reader sees why under "Couldn't verify", but the answer itself does not give ¥900 |
| Ambulance in Thailand | Right: 1669 |
| Opening hours of an invented castle | Declined. It does not say that the castle does not exist |
| Best sea beach in Chiang Mai | Corrects the mistake: the city has no sea. Its sources are ordinary websites |

## What the first recording showed

- **The first question failed.** Weather is stored for places, and the plan asked for whole countries, so nothing was found. A country now gives the weather of its places with stored weather.
- **It then searched for visa rules, confirmed none and did not say so.** It now says that entry rules could not be confirmed. The question was asked again after each of these two fixes. Both fixes have a test.
- **A comparison was misleading, so the question was replaced.** A review found it. The answer said that the train to Mount Koya takes 80 minutes. Its source says that this train ends at the foot of the mountain, where a cable car and a bus follow. The time it gave for the bus came partly from a page about 2022. The question about Nikko and Hakone took its place. The fault itself is not fixed: the agent can leave out that a journey goes on after the train.
- **Another question was replaced for a spelling mistake.** The answer about January in Sapporo, Nikko, Hakone and Kanazawa had the right numbers, but spelled Nikko as "Nikco". It was not asked again until it looked right. The question about June rain took its place.
