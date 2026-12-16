# Spec: add the KJV alongside the WEB

Status: built Dec 16, 2026. KJV content is done for Dec 17–25. Nov 29 – Dec 16 still need theirs; until then their KJV button is greyed out.

## The question

Can a reader switch the page to the King James Version and get **the same crossword**, with only the reading and the clues changing?

**Yes.** The grid depends only on the list of answer words, the key word, the grid size and the `must` flags (`place()` in `build.py`). It never reads the passage or the clues. If the KJV version of a day uses the same answer list, the builder produces the same grid, square for square. Saved progress is stored by date and square position (`advent:<date>` in `localStorage`), so it carries across a switch without any migration. That holds for days that are already live.

The cost is in the clues. Each answer has to stay the same while the text it points to changes underneath it.

## What changes in the KJV

I checked all 206 answers that appear in this season's grids against the KJV text of each day's passage:

| Result | Entries | What it means |
|---|---|---|
| Word is in the KJV passage and the clue doesn't quote the WEB | ~103 (50%) | Clue can probably stay as is. Still needs one read-through. |
| Word is in the KJV passage, but the clue quotes WEB wording, uses "Yahweh", or is a fill-in-the-blank | ~53 (26%) | Light edit: swap the quoted words for the KJV's. |
| Word is **not** in the KJV passage | ~50 (24%) | Needs a new kind of clue (see "Bridge clues"). |
| …of which are that day's key word | 9 | SHOOT, SMALL, SILENT, DAWN, FAVOR, SERVANT, MAGNIFIES, PONDERING, FULLNESS |

The misses come in three kinds:

1. **Different word.** shoot → *rod* (Isa 11:1), belt → *girdle* (11:5), silent → *dumb* (Luke 1:20), dawn → *dayspring* (1:78), servant → *handmaid* (1:38), trough → *manger*, terrified → *sore afraid*, labor → *travaileth*.
2. **Different spelling.** favor → *favour*, Savior → *Saviour*, fullness → *fulness*, Elizabeth → *Elisabeth*, Elijah → *Elias*, Immanuel → *Emmanuel*, Abijah → *Abia*.
3. **Different form.** magnifies → *doth magnify*, pondering → *pondered*, shines → *shineth*, knows → *knoweth*.

Changing the grid's spelling (FAVOR to FAVOUR) would change the grid, so the grid keeps the modern spelling and the clue points out the difference.

Day-by-day misses are listed in the appendix.

## Design

### 1. One grid, two sets of words around it

- The answer list in `content/advent.toml` stays the single source of truth for the grid. The KJV can't add, remove or respell an answer.
- A new file, `content/kjv.toml`, sits on top of it. For each date it gives:
  - `passage`: the KJV text, copied exactly from Bible Gateway (`version=KJV`).
  - `question`: optional. If left out, the WEB question is used.
  - `clues`: one entry for every answer **placed in that day's grid**. Words that didn't make the grid don't need a KJV clue.

```toml
[[day]]
date = 2026-12-01
passage = """
1 And there shall come forth a rod out of the stem of Jesse, and a Branch shall grow out of his roots:
…"""
[day.clues]
SHOOT  = { kind = "bridge", kjv_word = "rod", clue = "Modern word for the 'rod' that comes out of the stem of Jesse (v. 1)" }
JESSE  = { kind = "verse", clue = "His 'stem' still sends up new growth (v. 1)" }
BELT   = { kind = "bridge", kjv_word = "girdle", clue = "What KJV readers called a 'girdle': righteousness wears one (v. 5)" }
```

### 2. Bridge clues

This is a new third `kind`, next to `verse` and `reflection`. A bridge clue's answer is the modern word for something the KJV says another way. The solver still has to find the spot in the passage, so the clue still sends them back into the text, which is the point of the style guide.

- `kjv_word` is required. The builder checks that it appears in the KJV passage, the same way it checks `verse` answers today.
- Bridge clues show with a small "KJV→" tag, the same way reflection clues have their own style, so solvers know the answer won't be spelled out in the passage.
- Spelling differences use the same idea: `FAVOR = { kind = "bridge", kjv_word = "favour", clue = "What Mary found with God; the KJV spells it 'favour' (v. 30)" }`.

Example rewrites for the 9 key words:

| Date | Answer | KJV text | Draft clue |
|---|---|---|---|
| Dec 1 | SHOOT | "a rod out of the stem of Jesse" | Modern word for the "rod" that comes out of Jesse's stem (v. 1) |
| Dec 4 | SMALL | "little among the thousands of Judah" | Bethlehem was "little" among Judah's thousands: too ___ to count (v. 2) |
| Dec 9 | SILENT | "thou shalt be dumb"; "remained speechless" | What "dumb" and "speechless" both mean for Zacharias (vv. 20, 22) |
| Dec 11 | DAWN | "the dayspring from on high" | Today's word for the "dayspring" that visits us (v. 78) |
| Dec 14 | FAVOR | "thou hast found favour with God" | What Mary found with God; the KJV spells it "favour" (v. 30) |
| Dec 15 | SERVANT | "Behold the handmaid of the Lord" | What Mary calls herself, in plain English, when she says "handmaid" (v. 38) |
| Dec 17 | MAGNIFIES | "My soul doth magnify the Lord" | What Mary's soul "doth" to the Lord, said today (v. 46) |
| Dec 23 | PONDERING | "pondered them in her heart" | What Mary was doing when she "pondered them in her heart," in -ing form (v. 19) |
| Dec 25 | FULLNESS | "when the fulness of the time was come" | "The fulness of the time," in modern spelling (v. 4) |

### 3. Builder (`build.py`)

- Load `content/kjv.toml` if it exists. It's optional, so the site still builds without it.
- Build each grid once, from the WEB answer list, as today.
- For each translation, check:
  - Every placed answer has a clue.
  - `verse` answers appear in that translation's passage (whole word), and so does every `kjv_word`.
  - Clues that cite a verse (`v. 5`) point at a verse that is in the reading. This catches clues that still point to where the WEB had the word.
  - Warn on "Yahweh" in a KJV clue or question (the KJV says "the LORD").
  - The overlay can't list an answer the day doesn't have. That's an error, because it would mean someone tried to change the grid.
- Output: the WEB fields stay where they were (so nothing else had to change), and each puzzle gets a `versions` map. `clues` lines up with `entries` by position. The grid, numbering and answers stay exactly as they are now.

```json
{ "date": "2026-12-23", "passage": "(WEB)", "question": "(WEB)", "grid": [...],
  "entries": [ { "num": 1, "dir": "down", "answer": "KEPT", "clue": "(WEB)", "kind": "verse", ... } ],
  "versions": { "KJV": { "translation": "KJV", "passage": "...", "question": "...",
                         "clues": [ { "clue": "...", "kind": "verse" } ] } } }
```

### 4. Page (`site/index.html`)

- A **WEB | KJV** toggle next to the reading's source line.
- The choice is remembered in `localStorage` (`advent:translation`). `?t=KJV` in the URL overrides it, which makes sharing and testing easy.
- Switching re-renders the passage, clues, question and Bible Gateway link. The grid and the letters already typed stay put, because `saveKey` doesn't change.
- Printing uses whichever translation is showing.
- If a day has no KJV text yet, the toggle is greyed out for that day, so the work can ship a few days at a time.

### 5. Things that don't change

- **Quotes.** These are tied to the day, not the translation. Most of the Spurgeon quotes actually echo KJV wording, so they'll read more naturally on the KJV side. One exception: Maclaren's Dec 1 quote uses "shoot" and "bear fruit" (Revised Version wording), which the KJV reader won't see in their passage. It's fine as is, but worth knowing about.
- **Licensing.** The KJV is public domain in the US, like the WEB. (In the UK it's under Crown copyright through letters patent. That doesn't matter for this site, but the README should be honest about it.)
- **Reading plan and verse numbers.** All 27 passages have the same verse numbering in both translations.

### 6. Questions need a review too

About a third of the discussion questions quote the WEB. A few examples:

- Nov 29: "Verse 6 gives four names." The KJV's punctuation ("Wonderful, Counsellor, The mighty God…") reads as five.
- Dec 3: quotes "Yahweh our righteousness." The KJV has "The LORD our righteousness."
- Dec 9: quotes Elizabeth as "Thus has the Lord done to me." The KJV has "Thus hath the Lord dealt with me."

Each of these needs a KJV `question` override.

## Sizing

| Work | Estimate | Notes |
|---|---|---|
| Builder: overlay loading, `bridge` kind, per-translation checks, new JSON shape | 3–4 h | About 100 lines. The grid code isn't touched. |
| Tests: same grid with and without the overlay, bridge checks, stray-answer error, missing-clue error | 2 h | Plus one test that loads the real content and checks every day's grid against the WEB-only build. |
| Page: toggle, re-rendering, remembering the choice, `?t=`, bridge tag, print | 3–4 h | Includes checking on a phone. |
| README and style-guide updates | 1 h | |
| **Engineering subtotal** | **~1.5 days** | |
| Paste and check 27 KJV passages | 2–3 h | Copy from Bible Gateway, then check word for word, as was done for the WEB. |
| ~50 bridge clues | 4–5 h | The hardest writing. Each has to stay a study clue and not turn into a vocabulary quiz. |
| ~53 light clue edits | 2–3 h | Mostly swapping quoted words. |
| ~103 read-through-only clues | 1–2 h | |
| ~9 question overrides | 1 h | |
| Second-person review of all KJV clues | 3–4 h | Same standard as the original peer review. |
| **Content subtotal** | **~2–2.5 days** | Claude can draft all of it. That cuts the writing time a lot but not the review time. |
| **Total** | **~3.5–4 days** of focused work | About 1.5 days if Claude drafts the content and a person reviews it. |

### Timing for this season

It's Dec 16, and 9 days are left. Because the grids don't change, the KJV can launch mid-season without breaking anyone's saved progress, and with the greyed-out toggle it can ship a few days at a time. To be worth it this year, the engineering would need to land in about 2 days, with KJV content written for the remaining days first (Dec 17–25) and the earlier days filled in after. Otherwise, build it in January and launch with Advent 2027.

### Risks

- **Bridge clues getting dull.** If half of one day's clues are "modern word for X," it turns into a vocabulary quiz. Dec 9, 17, 18 and 20 have 4–5 misses each, so they need the most creative writing. Turning one or two of them into reflection clues is fine.
- **Grid drift.** Ruled out by design: the overlay can't touch answers, and a test checks the grids match.
- **Typing the WEB wording on a KJV day.** Impossible, since the answers are the same. The only risk is solver confusion, which the bridge tag handles.

## Appendix: answers on each day's grid that aren't in the KJV passage

★ marks the key word. These answers need a bridge clue or a reflection clue in the KJV.

| Date | Reference | Missing from KJV |
|---|---|---|
| Nov 29 | Isaiah 9:2, 6–7 | none (SHOULDERS → "shoulder" is a candidate that didn't make the grid) |
| Nov 30 | Genesis 12:1–3 | LEAVE ("Get thee out") |
| Dec 1 | Isaiah 11:1–5 | SHOOT★ (rod), BELT (girdle) |
| Dec 2 | Isaiah 7:10–14 | LISTEN ("Hear ye now") |
| Dec 3 | Jeremiah 33:14–16 | WORD ("that good thing") |
| Dec 4 | Micah 5:2–5 | SMALL★ (little), CLANS (thousands), ANCIENT (of old), LABOR (travaileth) |
| Dec 5 | Isaiah 40:28–31 | WEAK (faint) |
| Dec 6 | Isaiah 40:1–5 | none |
| Dec 7 | Malachi 3:1–4 | none |
| Dec 8 | Luke 1:5–17 | ABIJAH (Abia), ELIZABETH (Elisabeth), ELIJAH (Elias) |
| Dec 9 | Luke 1:18–25 | SILENT★ (dumb), SURE (Whereby shall I know), BELIEVE (believest), SIGNS (beckoned), TIME (season) |
| Dec 10 | Luke 1:57–66 | NEIGHBORS (neighbours), HEART (hearts) |
| Dec 11 | Luke 1:67–79 | DAWN★ (dayspring) |
| Dec 12 | Mark 1:1–8 | SPIRIT (Holy Ghost) |
| Dec 13 | Isaiah 35:1–6 | DEER (hart) |
| Dec 14 | Luke 1:26–33 | FAVOR★ (favour) |
| Dec 15 | Luke 1:34–38 | SERVANT★ (handmaid), SPIRIT (Holy Ghost), ELIZABETH (Elisabeth) |
| Dec 16 | Luke 1:39–45 | GREETED (saluted) |
| Dec 17 | Luke 1:46–55 | MAGNIFIES★ (magnify), SAVIOR (Saviour), THRONES (seats), LOWLY (low estate) |
| Dec 18 | Matthew 1:18–21 | PREGNANT (with child), RIGHTEOUS (a just man) |
| Dec 19 | Matthew 1:22–25 | IMMANUEL (Emmanuel), NAMED (called his name) |
| Dec 20 | 1 John 4:7–12 | KNOWS (knoweth), REVEALED (manifested), SACRIFICE (propitiation), REMAINS (dwelleth) |
| Dec 21 | Luke 2:1–7 | CLOTH (swaddling clothes), TROUGH (manger) |
| Dec 22 | Luke 2:8–14 | TERRIFIED (sore afraid), NEWS (good tidings) |
| Dec 23 | Luke 2:15–20 | PONDERING★ (pondered), SKY (heaven) |
| Dec 24 | John 1:1–5, 14 | LIVED (dwelt) |
| Dec 25 | Galatians 4:4–7 | FULLNESS★ (fulness), CHILDREN (sons) |

These were found by checking each answer as a whole word against a public-domain KJV text. Before writing clues from this list, each passage should be checked against Bible Gateway's KJV.
