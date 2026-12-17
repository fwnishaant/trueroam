# Phase 3: agent and baseline scores

Created 2026-12-17 by `tra eval-agent`. Every run is shown.

| Measure | Agent 1 | Agent 2 | Baseline 1 | Baseline 2 |
|---|---|---|---|---|
| Single-source: all expected facts | 6 of 6 | 6 of 6 | 6 of 6 | 6 of 6 |
| Multi-source: all expected facts | 7 of 7 | 7 of 7 | 3 of 7 | 3 of 7 |
| Current facts: all expected facts | 3 of 3 | 3 of 3 | 3 of 3 | 3 of 3 |
| Hard questions: all expected facts | 6 of 8 | 3 of 8 | 5 of 8 | 6 of 8 |
| All of these together | 22 of 24 | 19 of 24 | 17 of 24 | 18 of 24 |
| Right to decline or correct | 4 of 4 | 4 of 4 | 4 of 4 | 4 of 4 |
| Declined with no reason given | 0 | 0 | 0 | 1 |
| Declined without need | 0 | 0 | 0 | 0 |
| Current facts that cite an official site | 3 of 3 | 3 of 3 | 0 of 3 | 0 of 3 |
| Numbers in the cited evidence | 99 of 99 | 96 of 96 | 88 of 98 | 79 of 85 |
| Answers with no citation | 0 | 0 | 0 | 0 |
| No usable answer | 0 | 0 | 0 | 0 |
| Middle time in seconds | 6.6 | 20.2 | 4.5 | 5.7 |
| AI calls for each question | 2.8 | 2.8 | 1.0 | 1.0 |
| Tokens for each question | 3,755 | 3,785 | 4,324 | 4,264 |
| Web searches for each question | 0.2 | 0.3 | 1.0 | 1.0 |
| Stopped early by a limit | 0 | 0 | 0 | 0 |

**What this does not show.** Code checks whether expected facts and numbers are present, not whether each claim is supported. A number that the baseline worked out counts as not in the evidence. The agent's calculations count as evidence, because code made them. The development questions were used to tune the agent. The hard questions were not. 28 questions are a small sample.

## Answers with a problem

### m1-phuket-samui

**Question:** Which had less rain in an average December from 2016 to 2025, Phuket or Ko Samui, and by how much?

- Baseline 1: Numbers not in the cited evidence, or calculated: 238, 318, 80, 86, 87.3
  - Answer: Phuket had less rain in an average December from 2016 to 2025 with 135.8 mm compared to Ko Samui's 223.1 mm, making Ko Samui wetter by 87.3 mm (alternatively, based on other data sets in the evidence, Phuket averages 129 mm of rain compared to Ko Samui's 215 mm, a difference of 86 mm, or 80 mm compared to 318 mm, a difference of 238 mm).
- Baseline 2: Numbers not in the cited evidence, or calculated: 87.3
  - Answer: Phuket had less rain in an average December from 2016 to 2025, with 135.8 mm compared to Ko Samui's 223.1 mm, making it less by 87.3 mm.

### m3-koya-routes

**Question:** Compare reaching Mount Koya by limited express train from Namba in Osaka with the direct bus from Kyoto. How long does each take?

- Baseline 1: Expected facts missing: train 80 minutes
  - Answer: Taking the limited express train from Namba in Osaka to Mount Koya takes 80 to 90 minutes [1, 24, 26, 27]. In comparison, the direct Keihan Bus from Kyoto takes just under 3 hours [3].
- Baseline 2: Expected facts missing: train 80 minutes
  - Answer: Reaching Mount Koya by limited express train from Namba in Osaka takes about 80 to 90 minutes [1, 24, 26]. The direct bus from Kyoto takes just under 3 hours [3].

### m4-leh-january

**Question:** How cold is Leh in an average January, and what is the only way to get there in winter?

- Baseline 1: Expected facts missing: average low -13.5 °C
  - Answer: In January, Leh experiences an average daytime high ranging between -5.2°C and about 2°C, and an average nighttime low ranging from about -13°C to -15°C [9, 22, 24, 25]. The only way to get to Leh in the winter is by plane, as the highways are shut due to snow [1, 22, 23].
- Baseline 2: Expected facts missing: average low -13.5 °C
  - Answer: In an average January, Leh experiences very cold temperatures with an average high around -5.2 °C to 2 °C and an average low ranging from -13.1 °C to -15 °C [9, 22, 25, 26]. The only way to get there in winter is by plane, as snow shuts the mountain roads and highways [1, 22, 23, 26].

### m5-bangkok-pai

**Question:** I want to go from Bangkok to Chiang Mai by train and then on to Pai by minivan. How long does each part take?

- Baseline 2: Expected facts missing: minivan 3 hours
  - Answer: The train from Bangkok to Chiang Mai takes 12-15 hours [1] (or roughly 10-14 hours depending on the service [27], [28]). The minivan from Chiang Mai to Pai takes about 3 to 4 hours [27], [29], [30].

### m6-museum-hours

**Question:** What are the January opening hours of the Chichu Art Museum on Naoshima and the Abashiri Prison Museum?

- Baseline 1: Expected facts missing: Chichu 10:00 to 17:00
  - Answer: The Chichu Art Museum has a special winter closure from January 12 to March 19, 2027 (and is otherwise open from 10:00 to 17:00, with last entry at 16:00, except on Mondays) [22, 25]. The Abashiri Prison Museum is open daily from 09:00 to 17:00 [2].

### m7-nikko-hakone

**Question:** Compare the Tobu limited express from Asakusa to Nikko with the Odakyu highway bus from Shinjuku to Hakone. How long does each take?

- Baseline 1: Expected facts missing: Hakone 2 hours 30 minutes
  - Answer: The Tobu limited express from Asakusa to Nikko takes about 2 hours [1, 27] (or about 1 hour 50 minutes [24, 28]). The Odakyu highway bus from Shinjuku to Hakone (Togendai) takes about 2 hours and 25 minutes [3, 25, 26].
- Baseline 2: Expected facts missing: Hakone 2 hours 30 minutes
  - Answer: The Tobu limited express from Asakusa to Nikko takes about 2 hours [1, 26, 27], or approximately 1 hour and 50 minutes [24]. The Odakyu highway bus from Shinjuku to Hakone takes about 2 hours and 25 minutes [25], or 2 hours and 15 minutes [28].

### h1-june-rain

**Question:** Put Goa, Mumbai, Kochi and Bengaluru in order from least to most rain in an average June from 2016 to 2025, with the amount for each. How much more does the wettest get than the driest?

- Baseline 1: Numbers not in the cited evidence, or calculated: 655.4
  - Answer: From least to most rain in an average June from 2016 to 2025, the cities are: Bengaluru with 135.9 mm [12], Mumbai with 461.0 mm [10], Kochi with 500.6 mm [11], and Goa with 791.3 mm [9]. The wettest city (Goa) gets 655.4 mm more rain than the driest city (Bengaluru).
- Baseline 2: Numbers not in the cited evidence, or calculated: 655.4
  - Answer: From least to most rain in an average June from 2016 to 2025: Bengaluru gets 135.9 mm [12], Mumbai gets 461.0 mm [10], Kochi gets 500.6 mm [11], and Goa gets 791.3 mm [9]. The wettest (Goa) gets 655.4 mm more rain than the driest (Bengaluru) [9, 12].

### h2-january-cold

**Question:** Of Sapporo, Nikko, Hakone and Kanazawa, which has the coldest average low in January, which gets the most rain and snow that month, and how many degrees colder is the coldest one than Nikko? Use averages for 2016 to 2025.

- Baseline 1: Numbers not in the cited evidence, or calculated: 5.5
  - Answer: Using the 2016 to 2025 averages, Sapporo has the coldest average low in January at -10.1 °C [9], Kanazawa gets the most rain that month with 198.8 mm [12], and Sapporo's average low is 5.5 degrees Celsius colder than Nikko's average low of -4.6 °C [9, 10].
- Baseline 2: Numbers not in the cited evidence, or calculated: 5.5
  - Answer: Using averages for 2016 to 2025, Sapporo has the coldest average low in January at -10.1 °C [9], while Kanazawa gets the most rain that month with 198.8 mm [12]. Sapporo's average low is 5.5 degrees Celsius colder than Nikko's average low of -4.6 °C [9, 10].

### h3-otaru-wednesday

**Question:** I land at New Chitose Airport and take the Airport Rapid to Sapporo. The next day is an ordinary Wednesday, and I take the fastest train to Otaru. According to Wikivoyage, how long is each ride, and which is closed that day, the Otaru City Museum or the Bank of Japan Otaru Museum?

- Agent 1: Expected facts missing: New Chitose to Sapporo 45 minutes, Sapporo to Otaru 30 minutes
  - Answer: The JR Rapid Airport train connects New Chitose Airport directly with Sapporo in approximately 35–40 minutes. [1] The Bank of Japan Otaru Museum is closed on Wednesdays. (as of 2025-09-15) [11] Not found: train ride duration from Sapporo to Otaru.
- Agent 2: Expected facts missing: New Chitose to Sapporo 45 minutes
  - Answer: The JR Rapid Airport train connects New Chitose Airport directly with Sapporo in approximately 35-40 minutes. [1] The fastest train from Sapporo to Otaru, the Airport Rapid, takes 30 minutes. [2] The Bank of Japan Otaru Museum is closed on Wednesday. (as of 2025-09-15) [11] Not found: closure of the Otaru City Museum on Wednesday.
- Baseline 1: Expected facts missing: New Chitose to Sapporo 45 minutes, Sapporo to Otaru 30 minutes
  - Answer: The ride from New Chitose Airport to Sapporo on the Airport Rapid takes about 33 to 40 minutes [3, 24]. The next day, the fastest train from Sapporo to Otaru (the Airport Rapid) takes about 30 to 41 minutes [2, 23, 24]. On Wednesday, the Bank of Japan Otaru Museum is closed [1].
- Baseline 2: Expected facts missing: New Chitose to Sapporo 45 minutes, Sapporo to Otaru 30 minutes
  - Answer: The ride from New Chitose Airport to Sapporo takes approximately 33 to 37 minutes [2, 24, 27]. The fastest train from Sapporo to Otaru (the Airport Rapid) takes about 30 to 32 minutes [2, 26, 27]. On Wednesday, the Bank of Japan Otaru Museum is closed [1, 25].

### h4-lopburi-tuesday

**Question:** I want to go from Bangkok to Lopburi by train, stopping in Ayutthaya on the way. According to Wikivoyage, how long does each train ride take, and can I visit King Narai's Palace (Phra Narai Ratchaniwet) in Lopburi on a Tuesday?

- Agent 2: Expected facts missing: Bangkok to Ayutthaya 80 minutes to 2 hours
  - Answer: Trains from Bangkok to Lopburi take about 3 hours. [1] Trains from Ayutthaya to Lopburi take about one hour. [1] You cannot visit King Narai's Palace in Lopburi on a Tuesday because it is closed on Mondays and Tuesdays. (date unknown) [7]
- Baseline 1: Expected facts missing: Bangkok to Ayutthaya 80 minutes to 2 hours
  - Answer: The train ride from Bangkok to Ayutthaya takes about 48 minutes to 2 hours (or around 1 hour 15 minutes to 80 minutes depending on the service) [1, 3, 43], and the train ride from Ayutthaya to Lopburi takes about one hour [2, 40]. You cannot visit King Narai's Palace (Phra Narai Ratchaniwet) in Lopburi on a Tuesday because the palace is closed on Mondays and Tuesdays [5].

### h6-victoria-memorial

**Question:** I have a Japanese passport and want to see the museum galleries of the Victoria Memorial in Kolkata. What does its official website say a ticket costs me, on which weekday is it closed, and what is India's emergency number?

- Agent 2: Expected facts missing: closed on Mondays
  - Answer: For a visitor with a Japanese passport, a ticket to the museum galleries of the Victoria Memorial in Kolkata costs Rs. 500/- per head according to its official website. (page read on 2026-12-17, no date found) [1] India's emergency number is 112. [19] Not found: weekday on which the museum galleries are closed.

### h7-ladakh-feet

**Question:** According to Wikivoyage, how high are Keylong and Kargil, the usual overnight stops on the two roads to Leh? Give the heights in feet. Also give Leh's average low in June (2016 to 2025) in Fahrenheit.

- Agent 2: Expected facts missing: Keylong 10,157 ft, Kargil 8,835 ft
  - Answer: Leh has an average low in June from 2016 to 2025 of 42.4 °F. [2] [3] Not found: height of Keylong in feet; height of Kargil in feet.
- Baseline 1: Numbers not in the cited evidence, or calculated: 10157, 42.4, 8835
  - Answer: Keylong is at an altitude of 3,096 m (10,157 feet) and Kargil is at 2,693 m (8,835 feet). Leh's average low in June is 42.4 °F (5.8 °C) according to monthly averages from 2016 to 2025, or 45 °F according to the Leh-Ladakh climate summary table.
- Baseline 2: Numbers not in the cited evidence, or calculated: 10157, 42.4, 8835
  - Answer: Keylong has an altitude of 3,096 meters (approximately 10,157 feet), and Kargil has an altitude of 2,693 meters (approximately 8,835 feet). Leh's average low in June (from 2016 to 2025) was 5.8 °C, which is approximately 42.4 °F.

### h8-miyajima-pass

**Question:** How much is the one-day pass for Hiroshima's trams and the ferry to Miyajima? Give the adult price in Wikivoyage's Hiroshima guide, the price in its Miyajima guide, and the price on the tram company's own website.

- Agent 1: Expected facts missing: Hiroshima guide ¥1,000, tram company ¥1,000
  - Answer: The one-day pass that includes travel on the tram and the ferry to Miyajima costs ¥1000 for adults in Wikivoyage's Hiroshima guide. (as of 2026-11-30) [2] The 1 Day Streetcar and Ferry Pass costs ¥900 in Wikivoyage's Miyajima guide. (as of 2026-10-31) [1] Not found: price on the tram company's own website.
- Agent 2: Expected facts missing: tram company ¥1,000
  - Answer: The adult price for the one-day pass for Hiroshima's trams and the ferry to Miyajima in Wikivoyage's Hiroshima guide is ¥1000. (as of 2026-11-30) [1] The price in Wikivoyage's Miyajima guide is ¥900 for the 1 Day Streetcar and Ferry Pass and ¥1000 for the one-day ticket of the Visit Hiroshima Tourist Pass. (as of 2026-10-31) [3] Not found: price on the tram company's own website.
- Baseline 1: Expected facts missing: Miyajima guide ¥900
  - Answer: The adult adult price for the one-day pass that includes Hiroshima's trams and the ferry to Miyajima is ¥1000 according to Wikivoyage's Hiroshima guide [1], ¥900 according to its Miyajima guide [2], and ¥1,000 on the tram company's website [23].
- Baseline 2: Expected facts missing: Miyajima guide ¥900
  - Answer: The adult price for the one-day pass that includes Hiroshima's trams and the ferry to Miyajima is ¥1,000 according to Wikivoyage's Hiroshima guide, ¥900 according to its Miyajima guide, and 1,000 yen (or ¥1,000) on the tram company's website.
