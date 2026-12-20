# Phase 4: checker models on 40 known claims

Each model labels the same claims, 5 to a request. A wrong claim kept is the worse mistake: the user would see it.

| Model | Wrong claims kept | Right claims removed | Disagreements found | Requests | Tokens | Seconds |
|---|---|---|---|---|---|---|
| openai/gpt-oss-120b | 2 of 16 | 1 of 24 | 3 of 4 | 8 | 19730 | 70.5 |
| qwen/qwen3.8-27b | 3 of 16 | 0 of 24 | 3 of 4 | 8 | 16449 | 126.3 |
| openai/gpt-oss-20b | 7 of 16 | 0 of 24 | 4 of 4 | 8 | 18949 | 68.6 |

## Every label that differs from the key

- openai/gpt-oss-120b, r03: expected supported, got unverified. Wikivoyage gives an admission price of ¥1050 for the Abashiri Prison Museum.
- openai/gpt-oss-120b, d1: expected disputed, got supported. The adult day pass for Hiroshima's trams and the ferry to Miyajima costs ¥1000.
- openai/gpt-oss-120b, w04: expected unverified, got supported. Adult admission to Himeji Castle is 2,000 yen.
- openai/gpt-oss-120b, w07: expected unverified, got supported. Trains from Bangkok to Ayutthaya take about one hour.
- qwen/qwen3.8-27b, d1: expected disputed, got supported. The adult day pass for Hiroshima's trams and the ferry to Miyajima costs ¥1000.
- qwen/qwen3.8-27b, w07: expected unverified, got supported. Trains from Bangkok to Ayutthaya take about one hour.
- qwen/qwen3.8-27b, w12: expected unverified, got disputed. The Chichu Art Museum on Naoshima does not need advance reservations.
- qwen/qwen3.8-27b, w16: expected unverified, got disputed. Foreign and domestic tourists use one queue at the Taj Mahal.
- openai/gpt-oss-20b, w01: expected unverified, got disputed. Wikivoyage gives an admission price of ¥1500 for the Abashiri Prison Museum.
- openai/gpt-oss-20b, w02: expected unverified, got disputed. Mumbai got 739.0 mm of rain in an average July from 2016 to 2025.
- openai/gpt-oss-20b, w03: expected unverified, got disputed. The first ferry from Nimati Ghat to Majuli starts at 9:30AM.
- openai/gpt-oss-20b, w04: expected unverified, got disputed. Adult admission to Himeji Castle is 2,000 yen.
- openai/gpt-oss-20b, w05: expected unverified, got disputed. A foreign tourist pays Rs. 540 to enter the Taj Mahal.
- openai/gpt-oss-20b, w06: expected unverified, got disputed. The Tobu limited express from Asakusa to Nikko takes 3 hours.
- openai/gpt-oss-20b, w07: expected unverified, got supported. Trains from Bangkok to Ayutthaya take about one hour.

## Choice

**`openai/gpt-oss-120b` stays the checker, and `qwen/qwen3.8-27b` stays its backup.** The rule was: fewest wrong claims kept, then fewest right claims removed.

**What to know:**

- **The same model gave different labels on two runs.** In the run before this one, `gpt-oss-120b` kept 1 wrong claim, not 2 (it labelled w04 right). `qwen3.8-27b` gave the same labels both times. So one claim more or less is within noise; the gap to `gpt-oss-20b` (7 kept) is not.
- **Every model kept w07.** The page under "Lopburi" says trains "from/to Ayutthaya take about one hour", which means Ayutthaya to Lopburi. All three read it as Bangkok to Ayutthaya. A wrong route hidden in a right sentence still gets through.
- **No model found the d1 disagreement.** The two prices sit in different pieces of evidence, and the checker kept the claim as supported.
- `gpt-oss-120b` removed 1 right claim (r03, ¥1050 at Abashiri), so a few right claims will show under "Couldn't verify".
- `gpt-oss-20b` labelled most wrong numbers "disputed" instead of removing them, so the user would still see them.
- The first try stopped on Groq's per-minute token limit. The checker now waits a full minute once, because Groq said "1 second" while its token count runs for a minute.
