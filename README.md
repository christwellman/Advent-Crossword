# Advent Crossword

A small daily crossword for Advent 2026, from Sunday, November 29 through Christmas Day. Each day there is a short Bible reading, a mini crossword built from that reading, a quote from a well-known Christian writer, and a question to talk about.

Live site: https://christwellman.github.io/Advent-Crossword/

## What a reader sees each day

1. **The reading.** A few verses printed in full on the page, with a link to read them on Bible Gateway.
2. **A quote.** A few lines from Charles Spurgeon, Alexander Maclaren, Andrew Murray or G.K. Chesterton that connect to the reading.
3. **The crossword.** A mini grid with 6 to 10 words. Most clues send you back into the passage ("Where the weight of government will rest (v. 6)"), so solving it means reading closely. A few clues are for reflection.
4. **The key word.** One answer is marked with a star. It is that day's big idea and is revealed in the "Talk about it" box once the puzzle is solved.
5. **A discussion question,** for a family, small group or quiet moment.

Only today's puzzle and earlier days are shown. Each new day unlocks on its date. Progress is saved in your browser, and the puzzle or its answer key can be printed on one page.

## The plan for the season

There are four weeks, and each week has a theme and a part of the story:

| Week | Theme | Readings |
|---|---|---|
| 1 (Nov 29 – Dec 5) | Hope | Promises in the prophets: Isaiah, Genesis, Jeremiah, Micah |
| 2 (Dec 6 – 12) | Peace | Preparing the way: Malachi, Zacharias and Elizabeth, John the Baptist |
| 3 (Dec 13 – 19) | Joy | Mary and Joseph: the angel's visit, the Magnificat, Joseph's dream |
| 4 (Dec 20 – 24) | Love | The birth: 1 John 4, the manger, the shepherds, "the Word became flesh" |
| Christmas Day (Dec 25) | Love | Galatians 4:4–7: "when the fullness of the time came, God sent out his Son" |

All 27 readings are listed at the top of `content/advent.toml`. Some clues point back to earlier days. For example, Christmas Eve's "light" links to Isaiah 9 on day 1.

## Sources and permissions

Everything on the page can be freely shared:

- **Scripture:** the World English Bible (WEB), which is in the public domain. It is copied exactly from Bible Gateway, and every reading links back there.
- **King James Version (KJV):** readers can switch any day to the KJV with the WEB | KJV buttons under the reading. The choice is remembered, and `?t=KJV` in the link sets it. The KJV is public domain in the US. (In the UK it is under Crown copyright through letters patent.)
- **Quotes:** only writers whose work was published in 1930 or earlier, so it is public domain in the US. Every quote was checked word for word against the source it links to:
  - Spurgeon's sermons and *Morning and Evening* (on CCEL)
  - Maclaren's *Expositions of Holy Scripture* (on Bible Hub)
  - Andrew Murray's *Waiting on God* (on CCEL)
  - Chesterton's *The Everlasting Man* (on Standard Ebooks)
- **Clues and questions** are our own.

**Licenses:** the code is [MIT](LICENSE). Our own clues, questions and reading plan are [CC BY 4.0](LICENSE-CONTENT.md), so you can reuse or adapt them with credit. The Scripture and quotes stay public domain, and each quote's license is recorded next to it in the content file and shown on the page.

## How it works

There are three parts.

1. **The content: `content/advent.toml`.** All the days live in one plain-text file. Each day has its date, theme, reading, key word, question, quote, and a list of 8 to 12 candidate words with clues. Nothing about the grid is written by hand.
2. **The builder: `build.py`.** A short Python script reads the content file and does two jobs.
   - *It checks everything.* Every day in the reading plan must have a puzzle, and every puzzle must match the plan and the right weekly theme. Every answer must be letters only. The key word must be one of the words. Every quote needs its author, work, link and license. If something is wrong, the build stops and says which day and what to fix.
   - *It makes the crosswords.* It starts with the key word across the top, then fits in the other words one at a time wherever they cross best, keeping the grid small (9×9 on weekdays, 11×11 on Sundays). It tries a few different orders and keeps the grid with the most words. A word marked `must = true` always goes in, which keeps central words like BETHLEHEM from being left out. The same content always produces the same grid, so a reader's saved progress stays valid.

   *It adds the KJV.* `content/kjv.toml` gives a day its KJV passage and KJV clues for the same answers. It can't add, drop or respell an answer, so the grid is exactly the WEB grid and a reader's letters stay put when they switch. Where the KJV says something another way ("manger" for TROUGH, "favour" for FAVOR), the clue is a *bridge* clue that names the KJV word, and the build checks that word is in the passage. See `docs/kjv-translation-spec.md`.

   The output is one file, `site/puzzles.json`.
3. **The web page: `site/index.html`.** One self-contained page reads `puzzles.json` and shows the right day. It works out the season's dates and week names from that file, so they live in one place. It needs no server code or accounts. It handles typing, arrow keys, checking answers, revealing, saving progress and printing. The design is bold and modern in deep green and cranberry red, and it works on phones.

**Publishing** is automatic. Pushing to the `main` branch on GitHub runs the tests, builds the puzzles and publishes the `site` folder to GitHub Pages.

## Working on it

- **Add or edit a day:** edit `content/advent.toml`. Instructions and a clue style guide are at the top of the file.
- **Add a day's KJV:** add a `[[day]]` to `content/kjv.toml` (instructions at the top). `python3 build.py --check` lists any answer in the grid that still needs a KJV clue.
- **Check your edits:** `python3 build.py --check`
- **Preview:** `python3 build.py && python3 -m http.server -d site`, then open `http://localhost:8000/?date=2026-12-05`. Adding `?date=` shows any day as if it were today. That only works on your own computer: on the live site `?date=` can't go past the real date, so nobody can open a puzzle early.
- **Tests:** `python3 -m pytest -q`
- **Publish:** commit and push to `main`.

It needs only Python 3.11 or newer, plus pytest for the tests. There are no other dependencies.

**Two cautions:**
- Once a day is live, don't change its words, or anything else that changes its grid. Saved progress is stored by square position, so a new layout would scramble it.
- Dec 16 has only 6 words, the minimum. Re-run `python3 build.py --check` after editing it. If a `must = true` word stops fitting, swap in a different candidate word.
