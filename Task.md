# Tasks

Detail for each task: [Phase 1 plan](docs/superpowers/plans/2026-12-15-phase-1-foundation.md)

## Phase 1: Foundation
- [x] 1. Project setup and settings
- [x] 2. AI and search connections
- [x] 3. Download and read the Wikivoyage dump
- [x] 4. Turn guides into structured data
- [x] 5. Assign countries and save guides
- [x] 6. Country facts
- [x] 7. Monthly climate
- [x] 8. Place profiles, coverage report and accuracy check
- [x] Independent review and fixes

## Phase 3: Agent
- [x] 1. Harder questions and official sites
- [x] 2. Limits and dependable AI calls
- [x] 3. Plan
- [x] 4. Sources
- [x] 5. Grade, search again and calculate
- [x] 6. Write
- [x] 7. The graph and `tra ask`
- [x] 8. Compare with the baseline
- [x] Independent review and fixes
- [x] Run the fixed agent on the 20 development questions

## Phase 3b: Improve the agent
- [x] 1. Keep all evidence that grading did not reject
- [x] 2. Search again in code for plan steps with no evidence
- [x] 3. Also search the guides with the user's own question
- [x] 4. Search the web for opening hours, to find closures
- [x] 5. Correct a wrong idea instead of declining
- [x] Tune on the development and old hard questions
- [x] Test on the 8 new questions and report
- [x] Fresh review and fixes

## Phase 4: Checking and safety
- [x] 1. Numbers in a claim must be in its evidence
- [x] 2. A second model checks every claim
- [x] 3. Choose the checker on real claims
- [x] 4. Show the checked answer
- [x] 5. Medical, legal and emergency questions go to official help
- [x] 6. Planted pages cannot steer the agent
- [x] 7. Run the checked agent and report
- [x] Fresh review and fixes

## Phase 5: Guides and interface
- [x] 1. Three looks for the owner
- [x] 2. Gather a place's source material
- [x] 3. Day plans and routes from map points
- [x] 4. Write and check guides
- [x] 5. The local API
- [x] 6. The web site
- [x] 7. Style it, write the featured guides, and try it
- [x] Fresh review and fixes

## Owner
- [x] Create free Gemini, Groq and Tavily keys
- [x] Add them to `.env`
- [x] Read the Gemini limits in AI Studio and add them to [the decision](docs/decisions/001-models-and-quotas.md)
- [x] Try the Phase 1 result and approve Phase 2
- [x] Review the [Phase 2 plan](docs/superpowers/plans/2026-12-16-phase-2-search-and-baseline.md)
- [x] Check the [20 development questions](evals/dev_questions.yaml) and their expected answers
- [x] Approve Phase 2
- [x] Review the [Phase 3 plan](docs/superpowers/plans/2026-12-16-phase-3-agent.md)
- [x] Check the [8 hard questions](evals/hard_questions.yaml), their answers and the [official sites](config/official_sites.yaml)
- [x] Choose the next step after Phase 3 (improve the agent first)
- [x] Choose the next step after Phase 3b (Phase 4)
- [x] Review the [Phase 4 plan](docs/superpowers/plans/2026-12-20-phase-4-checking-and-safety.md)
- [x] Check the labels of [the 40 claim cases](docs/reports/phase-4-claim-cases.md)
- [x] Approve Phase 4
- [x] Review the [Phase 5 plan](docs/superpowers/plans/2026-12-21-phase-5-guides-and-interface.md)
- [x] [Phase 6 plan](docs/superpowers/plans/2026-12-23-phase-6-all-countries.md): 108 guides (A), two checkers, steps 1 to 3 may start
- [x] Approve Phase 5 (given on 2026-12-23 for when it is done; done the same day)
- [x] Approve Phase 6 steps 4 to 6 (given on 2026-12-24)
- [x] Approve [Phase 6](docs/reports/phase-6-all-countries.md) (given on 2026-12-25 for when its open faults are fixed; done the same day)
- [x] Review [the 80 final questions](docs/reports/phase-7-questions.md) (approved on 2026-12-25)
- [x] Mark at least 30 claims in [the claim sheet](docs/reports/phase-7-claims.md) (claims 1 to 30, all supported, 2026-12-26)
- [x] Approve Phase 7 (2026-12-26)
- [x] Fix the agent's 7 real faults and the leaked checker notes in refusals (owner's decision, 2026-12-26) ([list](docs/reports/phase-7-failures.md)). The 80 questions no longer count as unseen
- [x] Approve the [Phase 8 plan](docs/superpowers/plans/2026-12-26-phase-8-launch.md) (2026-12-26): hide the email address in the commits, keep the short excerpts of other websites, MIT licence, public repository
- [x] Look at the new design (approved 2026-12-27) ([plan](docs/superpowers/plans/2026-12-26-phase-8-landing.md)) and the 30 photos. Any photo can be changed
- [x] Empty public repository made: https://github.com/fwnishaant/trueroam. GitHub's private email address is switched on (2026-12-26)
- [x] Say yes to the first push (2026-12-27)
- [ ] Open the [public site](https://fwnishaant.github.io/trueroam/) on a phone, and approve Phase 8
- [ ] Read the video script, resume lines and interview notes in `private/`, and keep a copy
- [x] Give the website template (two templates, 2026-12-26)
- [x] Entry rules after the final country run (0 of 9 answered): the owner keeps the strict rule (2026-12-25)
- [x] Decide how much weather to load: the first three places of each country (2026-12-25)
- [x] Decide the t4 key: the owner chose ¥800 (official site) on 2026-12-24
- [ ] Try `tra ask` and read [the Phase 3 report](docs/reports/phase-3-agent.md)
- [x] Approve the [Phase 3b plan](docs/superpowers/plans/2026-12-19-phase-3b-improve-agent.md) and check the [8 new test questions](evals/test_questions.yaml)

## Later phases
- [x] 2. Search and baseline: [plan](docs/superpowers/plans/2026-12-16-phase-2-search-and-baseline.md)
- [ ] 3. Agent: [plan](docs/superpowers/plans/2026-12-16-phase-3-agent.md)
- [x] 4. Checking and safety: [plan](docs/superpowers/plans/2026-12-20-phase-4-checking-and-safety.md)
- [x] 5. Guides and interface: [report](docs/reports/phase-5-guides.md)
- [x] 6. All countries: [plan](docs/superpowers/plans/2026-12-23-phase-6-all-countries.md), [report](docs/reports/phase-6-all-countries.md)
- [x] 7. Final testing: [plan](docs/superpowers/plans/2026-12-25-phase-7-final-testing.md), [scores](docs/reports/phase-7-scores.md), [failures](docs/reports/phase-7-failures.md). [judges](docs/reports/phase-7-judge.md). Done: the final run of both systems, every answer read, claims judged (59 of 60 supported). Approved by the owner (2026-12-26)
- [ ] 8. Launch: [plan](docs/superpowers/plans/2026-12-26-phase-8-launch.md). Built: Results page, demo, README, licence, notes, GitHub checks. Reviewed, and the findings fixed. New design built. Published on 2026-12-27. Left: the owner approves the phase

## Version 2 ideas
- Look for dated closures with a search of their own: a yearly closure is missed when the web search returns only the normal hours (m6, Chichu Art Museum).
- Summer time for places that the time zone database does not list by name: Kosovo, Northern Cyprus, Akrotiri and Dhekelia, Transnistria.
- Say plainly that something does not exist, such as a metro in Queenstown (f71): the checker refuses it, because no source states it.
- When Groq is at a short limit and Cloudflare then fails in another way (a bad reply or a refused key), Cloudflare's error is shown and Groq's waiting time is lost. Not seen in the final run.
- Personalise: fit a guide to the month, trip length and interests.
