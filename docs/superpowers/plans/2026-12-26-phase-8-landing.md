# Landing page: addition to the Phase 8 plan (Task 6)

**Status: waiting for the owner's approval.** Nothing below is built.

**The owner's wish (2026-12-26):** the landing page should look like the template "Scroll Morph Hero". The moving pictures show countries with their names and beautiful places. After the transition, the chat box stands in the centre, and the design follows it.

**Template:** https://21st.dev/@prashantsom75/components/scroll-morph-hero

## What a visitor sees

1. **Scatter, line, circle (about 3 seconds).** 30 small photo cards, one for each fully covered country, fly in, form a line, then a circle. In the circle: "TrueRoam" and "Travel answers that show their sources".
2. **The circle opens into an arc** along the bottom, by itself. Each card shows its photo and the country's name.
3. **The chat box appears in the centre,** above the arc, with a few example questions.
4. **Scrolling turns the arc** through the countries, and then moves on to the rest of the page. Pointing at a card turns it over: the place's name and "Open guide". A click opens the guide of that country.

A key press, click or scroll during the first 3 seconds skips to step 3.

## The chat box

| Where | What it does |
|---|---|
| On the owner's computer | Asks the agent, as Ask does today. The steps and the answer appear below, and the cards go away. The privacy line stays |
| In the public demo | **Cannot answer new questions,** because nothing runs live. Typing finds the best matches among the 12 recorded questions, and a click opens the answer. A line in the box says so before the visitor types. With no match: "This demo has 12 recorded answers", and the list |

The list of the 12 questions stays on the page, below the arc.

## Choices

| Choice | Decision | Why |
|---|---|---|
| Code | Our own version of the animation, in `web/src/parts/Hero.tsx` and `style.css`. The template's code and pictures are not copied. The README credits it with a link | Its page states no licence, and the repository will be public under MIT |
| Packages | None added. CSS moves the cards | The template needs Tailwind, shadcn and framer-motion. The site uses none of them, and the look does not need them |
| Opening | By itself after the circle, not only after scrolling | In the template a visitor must scroll to see the centre. The chat box is the main thing and must not be hidden |
| Scrolling | The page's normal scroll | The template takes over the mouse wheel, so nobody could reach anything below it |
| Photos | One place for each of the 30 countries, from Wikimedia Commons, free licences only (CC0, public domain, CC BY, CC BY-SA). Saved in the project, about 400 pixels wide, together under 2 MB | The template's pictures are not ours. No request goes to another site |
| Photo credits | `web/src/photos.json` holds the place, photographer, licence and link of each. A "Photo credits" list at the foot of the landing page shows them | The licences ask for it |
| Other pages | Same content and labels, new style: near-white background, dark grey text, round corners, soft shadows, system font | One look for the whole site. No font to load or license |

## Tasks

### Task 6a: Photos

- [ ] Find a photo for each of the 30 countries, of a place that the country's guide or its places name. Read the licence, photographer and page of each from the Commons API.
- [ ] Look at every photo: the right place, no recognisable person as the subject, good in a small upright card.
- [ ] Make one sheet with all 30 and their names. **The owner approves it before it is used.**
- [ ] Test: every country has a photo file, a place, a photographer, an allowed licence and a link.

### Task 6b: The landing page

- [ ] Tests that fail first: the chat box is usable at once with reduced motion; a key press skips the opening; each card is a link with the country's name; in the demo, typing "Hiroshima" finds its question and "Paris hotels" shows the no-match text and no answer; on the laptop the box still asks the agent.
- [ ] Build `Hero.tsx`. `Ask.tsx` and `Recorded.tsx` use it.
- [ ] Phone (375 wide): 15 cards, chat box fully visible without scrolling, nothing wider than the screen.
- [ ] With "reduce motion" switched on: no flying and no turning, the arc and chat box stand there at once.

### Task 6c: The other pages, and checks

- [ ] New style for answers, guides and results, only in `style.css`.
- [ ] Check by keyboard alone, text contrast of at least 4.5 to 1, 375 and 1280 wide, printing a guide, and all 12 answers and 141 guides in the built demo.
- [ ] All Python and web tests pass. New README picture. Commit. Then the owner looks at it.

## Not included

Dark mode, sound, videos, a map, a photo on each guide page, and live answers in the public demo.

## Risks

- **Phones:** 30 moving photos can be slow on an old phone, so phones get 15.
- **A photo can show the wrong place.** Commons titles are written by volunteers. Each is looked at, and its description is read.
