# Phase 5: guides and the website

Created 2026-12-21. **Draft:** 11 of 33 guides are written; the rest wait for Groq's free daily allowance. Parts marked *pending* are filled in when they are done.

## What was built

- **Guides.** For each featured place and country, code gathers the guide's sections, the country's facts and ten years of climate. Gemini writes short claims in two calls (the guide, then the practical manual). Each claim must cite its sources, pass the Phase 4 rules (every number must be in its source) and be checked by Groq `gpt-oss-120b`. Unchecked claims are removed and listed under "Couldn't verify".
- **Entry rules are never written in advance.** They change often, so the guide shows "Check latest", which asks the agent live, with official sites first. Entry rules found in the source guide are left out and only counted.
- **Day plans and routes.** Code groups a place's sights by map distance, up to 4 a day, for 1, 3 and 5 days. A country gets a route through its featured places, starting near the capital. No travel times are given, because none are known.
- **A local website** (`tra serve`, http://127.0.0.1:8765, this computer only): Ask (answers with live steps, sources and how the answer was made), Guides (search with old names such as Bombay, guide pages, print) and Results (the reports). The look is a plain placeholder; the owner will give a template later.

## Guides written

| Guide | Claims kept | Removed | Parts not available |
|---|---|---|---|
| Kyoto | 39 | 0 | entry |
| Tokyo | 40 | 0 | best months, entry |
| Osaka | 47 | 2 | entry, health |
| Hiroshima | 45 | 3 | entry |
| Nara | 43 | 2 | best months, entry |
| Sapporo | 38 | 0 | best months, entry |
| Fukuoka | 43 | 3 | entry |
| Kanazawa | 33 | 1 | best months, entry |
| Nikko | 39 | 3 | entry, emergency |
| Hakone | 42 | 6 | best months, entry, emergency |
| Japan | 35 | 3 | best months, checklist, entry, arrival |

"Entry" is always empty on purpose (see above). Japan also had 6 entry rules left out.

**Cost:** 6 or 7 AI calls a guide (2 Gemini, 4 or 5 Groq), about 20,000 to 29,000 tokens, and 80 seconds when no limit is hit. Groq's free plan also limits tokens over a rolling day: after 11 guides (plus some tests) it refused every check for the rest of the evening, so expect about 11 guides a day.

## Reading guides against their sources

| Guide | Claims read | Wrong | Loosely worded |
|---|---|---|---|
| Tokyo | 40 | 0 | 3 |
| Japan | 40 | 0 | 0, but 6 were entry rules (now left out) |
| Thailand and India guides | *pending* | | |

Loosely worded claims in Tokyo: "the bridge's walkways" does not name the Rainbow Bridge; overseas cards are said to work at Japan Post ATMs, where the source says "most major bank ATMs"; "credit cards are widely accepted" drops "by major retailers".

## Problems found and fixed

- **Groq refused guide checks (413).** Groq counts a request as its prompt plus the reply it may give. 40 claims gave a cut-off 3,072-token reply, and the retry counted 8,902 tokens, over the 8,000 a minute. Checks now hold at most 10 claims, measure the whole request at 3 letters a token, and cap the reply at 2,000 tokens.
- **Visa rules leaked into "Getting there".** Wikivoyage puts them under "Get in". They are now left out wherever they appear, and only counted.
- **"Best months" was empty in 6 of 11 guides.** The climate listed every month but not which was warmest or wettest, so the checker rightly removed those claims. Code now works them out. Guides written before this fix keep the gap until rewritten.
- **Emergency numbers dropped in Hakone and Nikko,** because the writer filed them under another part. A claim whose sources all belong to one part now moves there.
- **The fresh review** found 0 critical and 4 important problems, all fixed: district guides (122 titles with a slash, such as Mumbai/South) could not be opened; a guide stopped by a limit showed "The server said 500"; removed entry rules were still printed; the size estimate was too low. A plain page load could also start writing a guide and spend quota; writing now needs a button press, and the server refuses requests that reach it under another name.

## Known gaps

- Day plans choose main sights by whether the place's own See and Do text names them, then by how much the guide says about them. That is a good sign, not a ranking: some days still hold minor sights, and the Taj Mahal appears under its guide entry's name, "Mausoleum".
- Phuket and Ko Samui have few sights with map positions, so their plans are short.
- An answer with more than 10 claims (about 2 of 65 past answers) takes a second check and a 60-second wait for Groq's minute limit.

## Fixed after the review

- Day plans lead with main sights, use all sights with a map position (not the first 20), skip airports and list each sight once. A one-sight day is used only when no fuller day exists. Goa now has plans.
- The checklist holds only advice the sources give (book, bring, buy), not repeated facts.
- Claims about something that has ended are removed. The Bangkok guide had "mourning period until October 2026".
- A question that waits says so, and is dropped if its page closes first. Progress, results and errors are announced to screen readers.
- A slow old search no longer replaces a newer one; `tra guide bombay` works; removed claims show their part.

## Tried in the browser

Searching "bombay" lists Mumbai first; the keyboard can reach every link and button; pages work at 1280 and 375 pixels; a district guide opens with "Write it now"; Results shows the reports. *Pending (needs Groq's allowance):* "Check latest" for an Indian passport holder, and one development question asked on the Ask page.
