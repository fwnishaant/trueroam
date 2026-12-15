# Memory

Decisions and lessons that later work needs. Newest first within each section.

## Owner's decisions
- 2026-12-16: Commits name only the owner. Never add Claude as author or co-author.
- 2026-12-15: Everything goes on drive D. Avoid drive C.
- 2026-12-15: Build Phase 1 in one session, with one independent review at the end.
- 2026-12-15: 30 countries, every place with a guide, featured places prepared in advance.
- 2026-12-15: Zero budget. Hybrid of local search and free cloud AI.
- 2026-12-15: Travel chosen because anyone can relate to it. Company financials was too niche.

## What we learned about the sources
- "Krabi" is a disambiguation page. The guide is "Krabi Town".
- Goa, Phuket and Ko Samui are "region" guides, so regions count as places.
- Templates hold real information, such as distances, prices and warnings. The parser records any template it does not know, and counts listing fields it does not save.
- Checking saved values cannot reveal missing ones. Always compare from the source to the database too.
- Page titles can contain invisible characters, and parent links can lead to pages that only list meanings. Corrections go in `config/parent_overrides.yaml`.
- A wide Japanese space after a web address hides the link's words from the parser.
- Tables hold fares, timetables and hospital numbers. They are saved one row per line.
- 54% of listings have no edit date, so "age unknown" is the normal case.
- Page properties put each row on its own line in the dump.
- Template names vary in capitalisation (`geo`, `Geo`, `IsPartOf`, `ispartof`).
- Listings have `lastedit` dates. One Kyoto temple price dates from 2020.
- Wikidata lists former capitals with an end date. Filter them out.
- Open-Meteo is estimated to count 10 years of daily data as about 260 calls.

## This computer
- Python 3.15 is the system version. The project uses 3.12 through uv.
- Downloads from the Python package site can be very slow. Allow long timeouts.
- Docker and the GitHub command-line tool are not installed.
