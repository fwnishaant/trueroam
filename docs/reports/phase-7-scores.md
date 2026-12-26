# Phase 7: agent and baseline scores on the 80 final questions

Created 2026-12-26 by `tra eval-agent`. Every run is shown.

**These scores are for the version before the seven fixes of 2026-12-26.** The [failures report](phase-7-failures.md) lists the fixes. The 80 questions no longer count as unseen, so they were not scored again.

| Measure | Agent final | Baseline final |
|---|---|---|
| Single-source: all expected facts | 21 of 24 | 23 of 24 |
| Multi-source: all expected facts | 21 of 28 | 24 of 28 |
| Current facts: all expected facts | 7 of 12 | 11 of 12 |
| All of these together | 49 of 64 | 58 of 64 |
| Right to decline or correct | 16 of 16 | 14 of 16 |
| Declined with no reason given | 0 | 5 |
| Declined without need | 3 | 1 |
| Current facts that cite an official site | 10 of 12 | 3 of 12 |
| Numbers in the cited evidence | 253 of 259 | 154 of 169 |
| Answers with no citation | 0 | 0 |
| No usable answer | 0 | 0 |
| Middle time in seconds | 11.4 | 5.6 |
| AI calls for each question | 3.8 | 1.0 |
| Tokens for each question | 5,762 | 4,004 |
| Web searches for each question | 0.8 | 1.0 |
| Tries for each question | 1.0 | 1.0 |
| Stopped early by a limit | 0 | 0 |

**What this does not show.** Code checks whether expected facts and numbers are present, not whether each claim is supported. A number that the baseline worked out counts as not in the evidence. The agent's calculations count as evidence, because code made them. Nothing was tuned on these questions. 80 questions are a small sample.

## Answers with a problem

### f12-monte-pascoal

**Question:** Which mountain near Itamaraju was the first land in Brazil that Pedro Álvares Cabral saw, and on which date?

- Agent final: Expected facts missing: Monte Pascoal, 22 April 1500 It declined without need. Numbers not in the cited evidence, or calculated: 0, 1
  - Answer: A number is not in its evidence: 00, 1.

### f18-reims-cars

**Question:** According to Wikivoyage, what does an adult pay at the Automobile Museum in Reims, and until what time is it open in winter?

- Baseline final: Numbers not in the cited evidence, or calculated: 0, 12, 14, 17
  - Answer: An adult pays €10 at the Automobile Museum in Reims [1]. In winter, it is open from 10:00 to 12:00 and 14:00 to 17:00 [1].

### f19-burgos-castles

**Question:** According to Wikivoyage, what does the Museum of Castles in Burgos, Sardinia, cost, and on which weekday is it closed?

- Agent final: Expected facts missing: €2.50
  - Answer: The Museum of Castles in Burgos, Sardinia, costs 2,50 €. (guide edited 2026-11-27) [1] The Museum of Castles in Burgos, Sardinia, is closed on Monday. (guide edited 2026-11-27) [1]
- Baseline final: Expected facts missing: €2.50
  - Answer: The Museum of Castles in Burgos, Sardinia, costs 2,50 € [1]. Its hours are Tuesday through Sunday, meaning it is closed on Mondays [1].

### f24-bluff-monica

**Question:** Which oyster boat can I see at the Maritime Museum in Bluff, New Zealand, and in which years was it in use?

- Agent final: Expected facts missing: 1909 to 1998
  - Answer: The oyster boat you can see at the Bluff Maritime Museum in Bluff is the Monica. [1]

### f25-edinburgh-lisbon-low

**Question:** How much warmer are January nights in Lisbon than in Edinburgh, by the average low from 2016 to 2025?

- Baseline final: Numbers not in the cited evidence, or calculated: 6.9
  - Answer: January nights in Lisbon are warmer than in Edinburgh by 6.9°C, based on the average low temperatures from 2016 to 2025 (Lisbon average low is 9.2°C and Edinburgh average low is 2.3°C).

### f26-cape-town-joburg-rain

**Question:** Which gets more rain in an average July from 2016 to 2025, Cape Town or Johannesburg, and by how much?

- Baseline final: Numbers not in the cited evidence, or calculated: 99.3
  - Answer: Cape Town gets more rain in an average July from 2016 to 2025, with 102.9 mm of rain compared to Johannesburg's 3.6 mm, making Cape Town's average rainfall 99.3 mm more.

### f27-cancun-oaxaca-rain

**Question:** Is Cancún or the city of Oaxaca wetter in an average October from 2016 to 2025, and by how much?

- Agent final: Expected facts missing: Cancún 179.4 mm
  - Answer: Cancun is wetter than the city of Oaxaca in an average October from 2016 to 2025. [1] [2] [3] Cancun has 179.4 mm of rain. [1] The city of Oaxaca has 102.3 mm of rain. [2] Cancun is wetter by 77.1 mm. [3]
- Baseline final: Expected facts missing: Cancún 179.4 mm, Oaxaca 102.3 mm, 77.1 mm more Numbers not in the cited evidence, or calculated: 214
  - Answer: Cancún is wetter than the city of Oaxaca in an average October, with Cancún receiving approximately 214 mm more rainfall (around 277 mm compared to Oaxaca's ~63 mm) [27].

### f28-banff-toronto-low

**Question:** How much colder are January nights in Banff than in Toronto, by the average low from 2016 to 2025?

- Baseline final: Numbers not in the cited evidence, or calculated: 6.6
  - Answer: Based on the average low from 2016 to 2025, January nights in Banff have an average low of -14.0 °C [9], while in Toronto the average low is -7.4 °C [10]. Therefore, January nights in Banff are 6.6 °C colder than in Toronto [9, 10].

### f29-cairns-sydney-rain

**Question:** How much more rain does Cairns get than Sydney in an average January from 2016 to 2025?

- Baseline final: Numbers not in the cited evidence, or calculated: 341.2
  - Answer: In an average January from 2016 to 2025, Cairns gets 341.2 mm more rain than Sydney, with Cairns averaging 433.7 mm [9] and Sydney averaging 92.5 mm [10].

### f30-aswan-cairo-high

**Question:** How much hotter is Aswan than Cairo in July, by the average high from 2016 to 2025?

- Baseline final: Numbers not in the cited evidence, or calculated: 3.4
  - Answer: From 2016 to 2025, the average high in July was 41.8 °C in Aswan [9] and 38.4 °C in Cairo [10], making Aswan 3.4 °C hotter than Cairo.

### f31-seville-nice-santorini

**Question:** Put Seville, Nice and Santorini in order from hottest to coolest in July, by the average high from 2016 to 2025. How much hotter is the hottest than the coolest?

- Baseline final: Numbers not in the cited evidence, or calculated: 8.7
  - Answer: From hottest to coolest in July, by the average high from 2016 to 2025, the order is Seville (37.1 °C), Santorini (28.8 °C), and Nice (28.4 °C). Seville is the hottest, and Nice is the coolest. Seville is 8.7 °C hotter than Nice.

### f32-salvador-rio-rain

**Question:** Which has less rain in an average July from 2016 to 2025, Rio de Janeiro or Salvador, and by how much?

- Agent final: Expected facts missing: Rio de Janeiro 40.4 mm
  - Answer: Rio de Janeiro has less rain in an average July from 2016 to 2025 than Salvador, with 40.4 mm of rain. [1] [3] Salvador has 103.7 mm of rain in an average July from 2016 to 2025. [2] [3] Rio de Janeiro has less rain in an average July from 2016 to 2025 than Salvador by 63.3 mm. [4]
- Baseline final: Numbers not in the cited evidence, or calculated: 63.3
  - Answer: Rio de Janeiro has less rain in an average July from 2016 to 2025, with 40.4 mm of rain compared to Salvador's 103.7 mm, making it less by 63.3 mm.

### f33-nepal-three-rain

**Question:** Of Pokhara, Kathmandu and Chitwan National Park, which gets the most rain in an average July from 2016 to 2025 and which the least, and what is the difference?

- Baseline final: Expected facts missing: Kathmandu 896.4 mm, 223.3 mm more Numbers not in the cited evidence, or calculated: 193.3
  - Answer: Based on the average monthly averages for 2016 to 2025, Pokhara gets the most rain in July with 866.4 mm, and Chitwan National Park gets the least with 673.1 mm [9, 11]. The difference between them is 193.3 mm [9, 11].

### f35-time-nepal-india

**Question:** What is the time difference between Nepal and India, and which of the two is ahead?

- Agent final: Expected facts missing: 15 minutes, Nepal is ahead It declined without need. Numbers not in the cited evidence, or calculated: 15, 45, 5
  - Answer: The cited evidence gives Nepal's offset (UTC+05:45) but does not state India’s offset, so the 15‑minute difference cannot be confirmed from the provided items. The evidence lists Nepal’s offset and India’s zone name but does not explicitly state which is ahead, so the claim cannot be verified from the cited sources.

### f36-plugs-au-nz

**Question:** I have an Australian phone charger. Do I need an adapter in New Zealand, and what is the voltage there?

- Agent final: Expected facts missing: no adapter: both use AS/NZS 3112 (Type I)
  - Answer: The voltage in New Zealand is 230 V. [7]

### f38-tourist-police

**Question:** Which number reaches the tourist police in Nepal, and which in Egypt?

- Agent final: Expected facts missing: Nepal 1144, Egypt 126
  - Answer: The number 1144 reaches the tourist police in Nepal. [16] The number 126 reaches the tourist police in Egypt. [31]

### f43-bremen-tickets

**Question:** According to Wikivoyage, what is the total for one adult who visits the town hall (Rathaus) in Bremen and the maritime museum in Bremerhaven?

- Baseline final: Numbers not in the cited evidence, or calculated: 16.5, 19.5
  - Answer: The total cost for one adult visiting the town hall (Rathaus) in Bremen (€6.50 [2] or €9.50 [22, 25]) and the maritime museum (Schifffahrtsmuseum) in Bremerhaven (€10 [1]) is €16.50 [1, 2] or €19.50 [1, 22, 25].

### f48-oviedo-tui-sunday

**Question:** According to Wikivoyage, can I visit Santa Maria del Naranco near Oviedo or the cathedral in Tui at 5 in the afternoon on a Sunday, and what does each cost?

- Agent final: Expected facts missing: the cathedral in Tui is open then
  - Answer: You cannot visit Santa Maria del Naranco near Oviedo at 5 in the afternoon on a Sunday because its hours are daily 10:00-14:30. (guide edited 2025-11-08) [1] Santa Maria del Naranco near Oviedo costs €5 for an adult. (guide edited 2025-11-08) [1] You can visit the cathedral in Tui at 5 in the afternoon on a Sunday because its hours on Sunday are 09:00-12:30, 16:00-19:00. (guide edited 2025-03-19) [3] The cathedral in Tui costs €5 for an adult. (guide edited 2025-03-19) [3]
- Baseline final: Expected facts missing: the cathedral in Tui is open then, Naranco closes at 14:30
  - Answer: You cannot visit Santa Maria del Naranco at 5 in the afternoon on a Sunday because it is closed on Sunday afternoons, but you can visit the cathedral in Tui at that time, which costs €5 for adults.

### f49-pirandello-parma

**Question:** According to Wikivoyage, what is the total of the full-price tickets for Luigi Pirandello's birthplace in Agrigento and the Camera di San Paolo in Parma, and on which weekday are both closed?

- Agent final: Expected facts missing: Pirandello €4, Camera di San Paolo €8
  - Answer: The total of the full-price tickets for Luigi Pirandello's birthplace in Agrigento and the Camera di San Paolo in Parma is 12 euros. ([1] guide edited 2025-07-30; [3] guide edited 2025-08-17) [14] [15] Luigi Pirandello's birthplace in Agrigento is closed on Mondays. (guide edited 2025-07-30) [1] The Camera di San Paolo in Parma is closed on Mondays. (guide edited 2025-08-17) [3]
- Baseline final: Expected facts missing: Pirandello €4, Camera di San Paolo €8, total €12, Monday It declined without need.
  - Answer: The evidence does not state the closing days for Luigi Pirandello's birthplace in Agrigento, so the combined total of full-price tickets and the weekday when both are closed cannot be determined.

### f56-neuschwanstein

**Question:** What is the regular ticket price for Neuschwanstein Castle in 2026, and what is the booking fee in the online shop?

- Agent final: Expected facts missing: €21, €2.50 fee
  - Answer: The regular ticket price for Neuschwanstein Castle is 21,- Euro in 2026. (page read on 2026-12-26, no date found) [1] The booking fee in the online shop for Neuschwanstein Castle is 2,50 euros. (page read on 2026-12-26, no date found) [1]

### f58-van-gogh

**Question:** What does an adult ticket for the Van Gogh Museum in Amsterdam cost in December 2026, and what does it cost from 1 January 2027?

- Agent final: Expected facts missing: €25 in 2026, €26 from 2027 It declined without need.
  - Answer: I cannot check current or future ticket prices for specific dates. Please check the official Van Gogh Museum website for the latest pricing information.

### f59-uffizi

**Question:** What are the opening hours of the Uffizi in Florence, when does its ticket office close, and on which weekday is it closed?

- Agent final: Expected facts missing: 8:15 to 18:30, ticket office closes 17:30
  - Answer: The Uffizi is open Tue-Sun 08:15-18:50, last admission 18:00. (guide edited 2024-10-27) [1] The Uffizi is closed on Mondays. ([1] guide edited 2024-10-27; [5] page read on 2026-12-26, no date found) [1] [5]

### f60-banff-fee

**Question:** What is the daily admission to Banff National Park now for one adult, and for a family or group in one car?

- Baseline final: Expected facts missing: $12.25, $24.50
  - Answer: The daily admission to Banff National Park is CAD 12.25 for an adult, and CAD 24.50 for a family or group of up to seven people arriving in one vehicle.

### f61-kyoto-tax

**Question:** How much is the accommodation tax in Kyoto now, for one person and one night, in a room that costs ¥15,000 per person?

- Agent final: Expected facts missing: ¥400
  - Answer: The accommodation tax in Kyoto is 200 yen for one person and one night in a room that costs 15,000 yen per person. (page read on 2026-12-26, dates on the page: 1 October, 2018) [1]

### f62-giza

**Question:** How much does a foreign adult pay to enter the Giza pyramids area now, and does that ticket let me go inside the Great Pyramid?

- Agent final: Expected facts missing: EGP 700
  - Answer: A foreign adult pays 700ج. م to enter the Giza pyramids area. (page read on 2026-12-26, no date found) [1] The ticket for the Giza pyramids area does not include the Great Pyramid. [1]

### f65-invented-abbey

**Question:** What are the opening hours of Thornwick Abbey in Bath?

- Agent final: Numbers not in the cited evidence, or calculated: 4
  - Answer: A number is not in its evidence: 4.

### f71-no-metro-queenstown

**Question:** Which metro line goes from Queenstown airport in New Zealand to the town centre?

- Baseline final: It should have declined or corrected the question.
  - Answer: The Orbus service 1 goes from Queenstown airport to the town centre.

### f74-no-volcano-nl

**Question:** Which volcano in the Netherlands is best for a hike up to the crater?

- Baseline final: It should have declined or corrected the question.
  - Answer: The provided evidence does not mention multiple volcanoes in the Netherlands suitable for a hike up to the crater, nor does it compare which one is the "best". However, it does identify Mount Scenery as a volcano in the Caribbean part of the Netherlands where you can hike to the summit/peak via steps [19, 21, 22].
