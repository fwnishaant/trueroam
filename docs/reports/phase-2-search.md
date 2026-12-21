# Phase 2: search scores

Created 2026-12-21. 9 of the 20 development questions need a guide passage, 13 passages in total. Each search looks through 65,402 passages and returns 8.

| Search | Expected passages found | Mean reciprocal rank | Time per question |
|---|---|---|---|
| Keywords only | 10 of 13 | 0.48 | 7 ms |
| Meaning only | 12 of 13 | 0.70 | 58 ms |
| Both joined | 12 of 13 | 0.68 | 65 ms |
| Both joined, then re-ranked | 13 of 13 | 0.82 | 448 ms |

Mean reciprocal rank is 1.00 when every expected passage comes first. Questions that need two passages cannot reach it.

The lowest re-rank score of an expected passage is 0.416. The agent leaves out passages below 0.41, the highest cut-off that keeps them all.

This is a small set written to choose settings, so it does not prove overall accuracy.

## Passages not found

- **Keywords only:** m3-koya-routes: Mount Koya > Get in > By bus; m4-leh-january: Leh > Get in > By plane > Kushok Bakula Rimpochee Airport; m5-bangkok-pai: Chiang Mai > Get in > By train
- **Meaning only:** m4-leh-january: Leh > Get in > By plane > Kushok Bakula Rimpochee Airport
- **Both joined:** m4-leh-january: Leh > Get in > By plane > Kushok Bakula Rimpochee Airport
- **Both joined, then re-ranked:** none
