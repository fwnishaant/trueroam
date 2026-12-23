# Phase 5: guides and the website

Created 2026-12-21. **Draft:** all 33 guides exist; the 11 of 2026-12-21 are being rewritten. Parts marked *pending* are filled in when they are done.

## What was built

- **Guides.** For each featured place and country, code gathers the guide's sections, the country's facts and ten years of climate. Gemini writes short claims in two calls (the guide, then the practical manual). Each claim must cite its sources, pass the Phase 4 rules (every number must be in its source) and be checked by Groq `gpt-oss-120b`. Unchecked claims are removed and listed under "Couldn't verify".
- **Entry rules are never written in advance.** They change often, so the guide shows "Check latest", which asks the agent live, with official sites first. Entry rules found in the source guide are left out and only counted.
- **Day plans and routes.** Code groups a place's sights by map distance, up to 4 a day, for 1, 3 and 5 days. A country gets a route through its featured places, starting near the capital. No travel times are given, because none are known.
- **A local website** (`tra serve`, http://127.0.0.1:8765, this computer only): Ask (answers with live steps, sources and how the answer was made), Guides (search with old names such as Bombay, guide pages, print) and Results (the reports). The look is a plain placeholder; the owner will give a template later.

## Guides written

| Guide | Written | Claims shown | Removed | Entry rules left out | Other parts not available |
|---|---|---|---|---|---|
| Tokyo | 2026-12-21 | 38 | 0 | 0 | best months, checklist |
| Kyoto | 2026-12-21 | 35 | 0 | 0 | - |
| Osaka | 2026-12-21 | 43 | 2 | 0 | health |
| Hiroshima | 2026-12-21 | 44 | 3 | 0 | checklist |
| Nara | 2026-12-21 | 42 | 2 | 0 | best months |
| Sapporo | 2026-12-21 | 37 | 0 | 0 | best months |
| Fukuoka | 2026-12-21 | 41 | 3 | 0 | - |
| Kanazawa | 2026-12-21 | 28 | 1 | 0 | best months |
| Nikko | 2026-12-21 | 40 | 3 | 0 | - |
| Hakone | 2026-12-21 | 41 | 6 | 0 | best months |
| Bangkok | 2026-12-23 | 46 | 1 | 2 | - |
| Chiang Mai | 2026-12-23 | 47 | 1 | 0 | - |
| Phuket | 2026-12-23 | 43 | 2 | 1 | - |
| Krabi Town | 2026-12-23 | 57 | 1 | 0 | - |
| Ayutthaya | 2026-12-23 | 43 | 0 | 0 | - |
| Chiang Rai | 2026-12-23 | 55 | 0 | 0 | - |
| Ko Samui | 2026-12-23 | 45 | 0 | 1 | - |
| Sukhothai | 2026-12-23 | 51 | 0 | 0 | - |
| Hua Hin | 2026-12-23 | 47 | 2 | 0 | checklist |
| Kanchanaburi | 2026-12-23 | 46 | 2 | 5 | checklist |
| Delhi | 2026-12-23 | 54 | 0 | 0 | - |
| Mumbai | 2026-12-23 | 52 | 1 | 0 | - |
| Jaipur | 2026-12-23 | 52 | 4 | 0 | - |
| Agra | 2026-12-23 | 40 | 1 | 1 | safety |
| Varanasi | 2026-12-23 | 59 | 0 | 0 | - |
| Goa | 2026-12-23 | 54 | 0 | 0 | - |
| Udaipur | 2026-12-23 | 49 | 0 | 0 | checklist |
| Bengaluru | 2026-12-23 | 50 | 1 | 0 | - |
| Kochi | 2026-12-23 | 54 | 0 | 1 | stay |
| Japan | 2026-12-21 | 35 | 3 | 6 | best months, checklist, arrival |

**Still to write:** Leh, Thailand, India. The guides of 2026-12-21 are rewritten after those. Entry rules are always left out on purpose (see above). Country facts (currency, plugs, voltage, calling code, emergency numbers) are now written by code, so the guides saved before that were repaired by script, without AI.

**Cost:** 6 or 7 AI calls a guide (2 Gemini, 4 or 5 Groq), about 20,000 to 29,000 tokens, and 80 seconds when no limit is hit. Groq's free plan also limits tokens over a rolling day: after 11 guides (plus some tests) it refused every check for the rest of the evening, so expect about 11 to 14 guides a day.

## Reading guides against their sources

| Guide | Claims read | Wrong | Loosely worded |
|---|---|---|---|
| Tokyo | 40 | 0 | 3 |
| Japan | 40 | 0 | 0, but 6 were entry rules (now left out) |
| Bangkok | 48 | 1 (expired) | 1 |
| Kanchanaburi | 46 | 1 (expired) | 0 |
| Agra | 40 | 0 | 0 |
| Delhi | 53 | 1 (one of three plug types) | 1 |
| Varanasi | 59 | 0 | 2 |

Loosely worded claims in Tokyo: "the bridge's walkways" does not name the Rainbow Bridge; overseas cards are said to work at Japan Post ATMs, where the source says "most major bank ATMs"; "credit cards are widely accepted" drops "by major retailers". In Bangkok, "the airport transfer" is the transfer between the two airports. In Delhi, asking at the station enquiry counter is listed as something to do before going. In Varanasi, "book a small guide or map book" should say "buy", and power outages are called "now rare" while another part of the same source says summer has many hours of them a day. The three wrong claims are fixed in the guides, and code now stops their causes. The other guides have not been read claim by claim.

**Checked by Qwen (2026-12-23).** `qwen/qwen3.8-27b` checked Leh, Thailand and India, to see if it can work beside `gpt-oss-120b`. Of their 125 claims, none contradicts its source. Three are loose: "Couples refrain from public displays of affection" (the source says it of places outside larger cities), "Check travel advisories before heading to Jammu and Kashmir" (the source says to ask your embassy or locally), and "You will need your credit card and passport to withdraw the money over the counter" (it does not say this is a cash advance). It removed 2 claims, both for words the source does not have. These readings show what it lets through on well written claims, not how many wrong ones it would catch; for that, see the [40 known claims](phase-4-checkers.md).

**Found in this reading, and fixed:**

- **12 prices in 10 guides showed too new a date.** The date note was the day the page was last edited, even where the page dates the price itself: Phuket's bus fare is "as of Nov 2022" but was shown as 2026-11-22. Code now shows the older date when it stands in the same sentence as the price. The saved guides were corrected. A date in another sentence is still missed.
- **India had nothing under "getting around".** Permit rules filled the space, and guides never show those. Passages with visa rules now come last. Thailand and India are rewritten for this.

## Problems found and fixed

- **Groq refused guide checks (413).** Groq counts a request as its prompt plus the reply it may give. 40 claims gave a cut-off 3,072-token reply, and the retry counted 8,902 tokens, over the 8,000 a minute. Checks now hold at most 10 claims, measure the whole request at 3 letters a token, and cap the reply at 2,000 tokens.
- **Visa rules leaked into "Getting there".** Wikivoyage puts them under "Get in". They are now left out wherever they appear, and only counted.
- **"Best months" was empty in 6 of 11 guides.** The climate listed every month but not which was warmest or wettest, so the checker rightly removed those claims. Code now works them out. Guides written before this fix keep the gap until rewritten.
- **Emergency numbers dropped in Hakone and Nikko,** because the writer filed them under another part. A claim whose sources all belong to one part now moves there.
- **The fresh review** found 0 critical and 4 important problems, all fixed: district guides (122 titles with a slash, such as Mumbai/South) could not be opened; a guide stopped by a limit showed "The server said 500"; removed entry rules were still printed; the size estimate was too low. A plain page load could also start writing a guide and spend quota; writing now needs a button press, and the server refuses requests that reach it under another name.

## Known gaps

- When a source page disagrees with itself, a guide can show only one side (Varanasi's power outages): each claim is checked against the passage it cites.
- Kochi has no "stay" part, because its source keeps hotels in the district guides.
- Day plans choose main sights by whether the place's own See and Do text names them, then by how much the guide says about them. That is a good sign, not a ranking: some days still hold minor sights, and the Taj Mahal appears under its guide entry's name, "Mausoleum".
- Phuket and Ko Samui have few sights with map positions, so their plans are short.
- "Check latest" will often say it has no recent rule: many official pages carry no date, and the search finds old ones first.
- An answer with more than 10 claims (about 2 of 65 past answers) takes a second check and a 60-second wait for Groq's minute limit.

## Fixed after the review

- Day plans lead with main sights, use all sights with a map position (not the first 20), skip airports and list each sight once. A one-sight day is used only when no fuller day exists. Goa now has plans.
- The checklist holds only advice the sources give (book, bring, buy), not repeated facts.
- Claims about something that has ended are removed. The Bangkok guide had "mourning period until October 2026".
- A question that waits says so, and is dropped if its page closes first. Progress, results and errors are announced to screen readers.
- A slow old search no longer replaces a newer one; `tra guide bombay` works; removed claims show their part.

## Found by reading and trying it live

- **Expired notices.** "Wear black, white or dark colours at temples" came from a mourning notice that ended in October 2026, and was in Kanchanaburi, Chiang Mai and Hua Hin. Paragraphs about something that has ended no longer reach the writer.
- **"Check latest" gave an old visa rule.** For an Indian passport and Thailand it showed 60 days visa-free, from an official page of July 2024. Newer reports say this was cut to 30 days in 2026. An entry rule is now shown only when its page has a date in the last six months; otherwise the page says why and lists the official pages. Every entry answer also says to confirm with the embassy.
- **Correct opening times were removed.** "6AM to 10PM" was read as the plain number 10. Times are now compared as times, in answers too.
- **False "Disputed" marks.** Several plug types of one country were marked as disagreeing.
- **Prices without a date.** Bus fares filed under another topic had none. Every amount of money now gets its date.

These changes to the agent (entry rules, times, disputes) came after Phase 4's scored runs, which were not run again. No answer in those runs held an entry rule, so entry answers have never been scored.

## Tried in the browser

Searching "bombay" lists Mumbai first; the keyboard can reach every link and button; pages work at 1280 and 375 pixels; a district guide opens with "Write it now"; Results shows the reports. A development question about plugs in Japan and India gave the right values in 6.5 seconds, with 7 of 7 claims kept. "Check latest" was tried for an Indian passport on the Bangkok guide: it now declines, as described above. The final, strictest version of that rule and the "Disputed" fix are covered by tests but were not tried live again.
