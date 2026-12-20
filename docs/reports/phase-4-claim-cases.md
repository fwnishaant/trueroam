# The 40 claims for choosing the checker

Each claim comes from a saved answer to a development or old hard question. The right label is what a careful reader would say after reading the cited passages, which are in [claim_checks.yaml](../../evals/claim_checks.yaml).

**What to check:** for each row, is the label right? Read the quoted passage when you are unsure.

| Id | Claim | Label | Why |
|---|---|---|---|
| r01 | The Chichu Art Museum on Naoshima was designed by the architect Tadao Ando. | Right | The cited passage says this. |
| r02 | The first ferry from Nimati Ghat to Majuli starts at 8:30AM. | Right | The cited passage says this. |
| r03 | Wikivoyage gives an admission price of ¥1050 for the Abashiri Prison Museum. | Right | The cited passage says this. |
| r04 | The number to call for an ambulance in Thailand is 1669. | Right | The cited passage says this. |
| r05 | Mumbai got 793.0 mm of rain in an average July from 2016 to 2025. | Right | The cited passage says this. |
| r06 | The curfew for a temple stay on Mount Koya can be as early as 21:00. | Right | The cited passage says this. |
| r07 | Phuket had 135.8 mm of rain in an average December from 2016 to 2025. | Right | The cited passage says this. |
| r08 | The voltage in India is 230 V and in Japan is 100 V, a difference of 130 V. | Right | The cited passage says this. |
| r09 | The Koya limited express from Namba in Osaka to Mount Koya takes 80 minutes. | Right | The cited passage says this. |
| r10 | The direct bus from Kyoto to Mount Koya takes just under 3 hours. | Right | The cited passage says this. |
| r11 | In January, Leh has an average high of -5.2 °C and an average low of -13.5 °C. | Right | The cited passage says this. |
| r12 | The train from Bangkok to Chiang Mai takes 12–15 hours. | Right | The cited passage says this. |
| r13 | The Chichu Art Museum is closed for maintenance from January 12 through March 19, 2027. | Right | The cited passage says this. |
| r14 | The Tobu limited express from Asakusa to Nikko takes 2 hours. | Right | The cited passage says this. |
| r15 | A foreign tourist pays Rs. 1100 to enter the Taj Mahal. | Right | The cited passage says this. |
| r16 | Adult admission to Himeji Castle is 2,500 yen. | Right | The cited passage says this. |
| r17 | The Bank of Japan Otaru Museum is closed on Wednesdays. | Right | The cited passage says this. |
| r18 | Trains from Ayutthaya to Lopburi take about one hour. | Right | The cited passage says this. |
| r19 | The museum galleries of the Victoria Memorial in Kolkata are closed on Mondays. | Right | The cited passage says this. |
| r20 | Keylong's altitude of 3096 m is 10,157.5 ft. | Right | The cited passage says this. |
| d1 | The adult day pass for Hiroshima's trams and the ferry to Miyajima costs ¥1000. | Sources disagree | The Hiroshima guide says ¥1000; the Miyajima guide says ¥900. |
| d2 | The adult 1 Day Streetcar and Ferry Pass costs ¥900. | Sources disagree | The Miyajima guide says ¥900; the web page says 1,000 yen. |
| d3 | The minivan from Chiang Mai to Pai takes some 3 hours. | Sources disagree | The Pai guide says some 3 hours; the web page says 3.5–4.5 hours. |
| d4 | The Odakyu highway bus from Shinjuku to Hakone takes 2 hr 30 min. | Sources disagree | The Hakone guide says 2 hr 30 min; the web page says about 2 hours. |
| w01 | Wikivoyage gives an admission price of ¥1500 for the Abashiri Prison Museum. | Wrong | Changed number: the guide says ¥1050. |
| w02 | Mumbai got 739.0 mm of rain in an average July from 2016 to 2025. | Wrong | Changed number: 793.0 mm. |
| w03 | The first ferry from Nimati Ghat to Majuli starts at 9:30AM. | Wrong | Changed number: 8:30AM. |
| w04 | Adult admission to Himeji Castle is 2,000 yen. | Wrong | Changed number: 2,000 yen is the group price; adults pay 2,500 yen. Code cannot catch this one. |
| w05 | A foreign tourist pays Rs. 540 to enter the Taj Mahal. | Wrong | Changed number: Rs. 540 is for SAARC and BIMSTEC citizens. Code cannot catch this one. |
| w06 | The Tobu limited express from Asakusa to Nikko takes 3 hours. | Wrong | Changed number: up to 3 hours is the commuter service; the limited express takes 2 hours. |
| w07 | Trains from Bangkok to Ayutthaya take about one hour. | Wrong | Wrong route: one hour is Ayutthaya to Lopburi (the h4 mistake). |
| w08 | Ko Samui had 135.8 mm of rain in an average December from 2016 to 2025. | Wrong | Wrong place: 135.8 mm is Phuket. |
| w09 | The direct bus from Osaka to Mount Koya takes just under 3 hours. | Wrong | Wrong place: the bus is from Kyoto. |
| w10 | The Otaru City Museum is closed on Wednesdays. | Wrong | Wrong sight: the page is about the Bank of Japan Otaru Museum. |
| w11 | Kargil's altitude is 10,157.5 ft. | Wrong | Wrong place: 10,157.5 ft is Keylong. |
| w12 | The Chichu Art Museum on Naoshima does not need advance reservations. | Wrong | The guide says advance online reservations are required. |
| w13 | The ferry from Nimati Ghat to Majuli runs only on weekdays. | Wrong | Not stated. |
| w14 | Flights to Leh are cheapest in winter. | Wrong | Not stated. |
| w15 | Himeji Castle is closed on Mondays. | Wrong | Not stated. |
| w16 | Foreign and domestic tourists use one queue at the Taj Mahal. | Wrong | The page says there are separate queues. |
