# Design

How the product should look and behave. The owner chooses the visual style from mockups in Phase 5, so colours and fonts are not decided yet.

## Screens

**Ask**
```
+------------------------------------+---------------------+
|  Ask a travel question...                        [Ask]   |
+------------------------------------+---------------------+
|  ANSWER                            |  RESEARCH TRACE     |
|  Direct answer first               |  Plan and searches  |
|  Comparison table                  |  Rejected evidence  |
|  Couldn't verify: ...              |  Claim checks       |
|  Sources, with date checked        |  AI calls, tokens   |
+------------------------------------+---------------------+
```

**Guides:** search a country or place to open its guide and manual.

**Results:** test scores beside the simple RAG baseline, including failures.

## Behaviour
- Give the answer first, then the reasons and sources.
- Recommend an option and explain why, instead of listing everything.
- Label claims as *Supported* or *Disputed*. List the rest under "Couldn't verify".
- Show the age of old prices and opening hours.
- Show gaps as "Not available", never as blank space.
- Label thin places "Limited information" and other countries "Basic coverage".
- Show progress during research, and say when a limit stopped it early.

## Wording
Plain, specific and calm. No hype, and no certainty the evidence doesn't support.

Full detail: [approved design](docs/superpowers/specs/2026-12-15-travel-research-agent-design.md)
