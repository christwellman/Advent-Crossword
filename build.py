"""Build Advent puzzles: content/advent.toml (+ optional content/kjv.toml) -> site/puzzles.json.

Usage: python3 build.py           # validate + write
       python3 build.py --check   # validate only (dry run)
"""
import datetime
import json
import re
import sys
import tomllib
from pathlib import Path

THEME_ORDER = ["hope", "peace", "joy", "love"]  # one per Advent week
THEMES = set(THEME_ORDER)
KINDS = {"verse", "reflection"}
ALT_KINDS = KINDS | {"bridge"}  # bridge: answer is today's word for `kjv_word`, which is in the passage
MIN_WORDS, MAX_WORDS = 6, 10
ACROSS, DOWN = (0, 1), (1, 0)
ROOT = Path(__file__).parent


class ContentError(Exception):
    pass


def _fits(cells, used, word, r, c, d):
    """Crossing count if `word` can sit at (r, c) going `d`, else -1."""
    dr, dc = d
    if (r - dr, c - dc) in cells or (r + dr * len(word), c + dc * len(word)) in cells:
        return -1
    crossings = 0
    for i, ch in enumerate(word):
        p = (r + dr * i, c + dc * i)
        if p in cells:
            if cells[p] != ch or d in used[p]:
                return -1
            crossings += 1
        elif (p[0] + dc, p[1] + dr) in cells or (p[0] - dc, p[1] - dr) in cells:
            return -1  # would touch a parallel neighbour and form a junk word
    return crossings


def _span(positions):
    rows = [p[0] for p in positions]
    cols = [p[1] for p in positions]
    return max(rows) - min(rows) + 1, max(cols) - min(cols) + 1


def place(answers, key, size, must=()):
    """Deterministic placement. Returns [(word, row, col, dir)] normalised to (0, 0).
    `must` words get first pick of positions; then the greedy placer runs once per rotation of the
    remaining candidates and the layout with the most words wins."""
    if len(key) > size:
        return []
    must = [w for w in must if w != key]
    rest = sorted((a for a in answers if a != key and a not in must), key=lambda a: (-len(a), a))
    tries = [_greedy(must + rest[k:] + rest[:k], key, size) for k in range(max(1, len(rest)))]
    tries = [t for t in tries if {w for w, *_ in t} >= set(must)] or tries
    return max(tries, key=len)  # max() keeps the first on ties, so output is stable


def _greedy(rest, key, size):
    cells, used, placed = {}, {}, []
    rest = list(rest)

    def put(w, r, c, d):
        for i, ch in enumerate(w):
            p = (r + d[0] * i, c + d[1] * i)
            cells[p] = ch
            used.setdefault(p, set()).add(d)
        placed.append((w, r, c, d))

    put(key, 0, 0, ACROSS)
    progress = True
    # ponytail: greedy first-fit by crossings then compactness, retried per rotation; real backtracking if days still fail to fill
    while progress and rest and len(placed) < MAX_WORDS:
        progress = False
        for w in list(rest):
            best = None
            for (pr, pc), ch in sorted(cells.items()):
                for i, wc in enumerate(w):
                    if wc != ch:
                        continue
                    for d in (ACROSS, DOWN):
                        r, c = pr - d[0] * i, pc - d[1] * i
                        n = _fits(cells, used, w, r, c, d)
                        if n < 1:
                            continue
                        new = [(r + d[0] * k, c + d[1] * k) for k in range(len(w))]
                        h, wd = _span(list(cells) + new)
                        if h > size or wd > size:
                            continue
                        score = (n, -h * wd)
                        if best is None or score > best[0]:
                            best = (score, r, c, d)
            if best:
                put(w, *best[1:])
                rest.remove(w)
                progress = True
                if len(placed) == MAX_WORDS:
                    break
    r0 = min(p[0] for p in cells)
    c0 = min(p[1] for p in cells)
    return [(w, r - r0, c - c0, d) for w, r, c, d in placed]


def _validate(day, label, errors, warnings):
    if not isinstance(day.get("date"), datetime.date):
        errors.append(f"{label}: date must be a TOML date like 2026-11-29")
    if day.get("theme") not in THEMES:
        errors.append(f"{label}: theme must be one of {sorted(THEMES)}")
    for field in ("reference", "translation", "passage", "key_word", "question"):
        if not str(day.get(field, "")).strip():
            errors.append(f"{label}: missing {field}")
    seen = set()
    for i, w in enumerate(day.get("words", [])):
        a = str(w.get("answer", ""))
        if not re.fullmatch(r"[A-Za-z]+", a):
            errors.append(f"{label}: word {i + 1} answer {a!r} must be letters only")
        if not str(w.get("clue", "")).strip():
            errors.append(f"{label}: {a or f'word {i + 1}'} has no clue")
        if w.get("kind") not in KINDS:
            errors.append(f"{label}: {a} kind must be 'verse' or 'reflection'")
        if a.upper() in seen:
            errors.append(f"{label}: {a} listed twice")
        seen.add(a.upper())
        if w.get("kind") == "verse" and not re.search(rf"\b{re.escape(a)}\b", day.get("passage", ""), re.I):
            warnings.append(f"{label}: verse answer {a} not found in passage")
    if str(day.get("key_word", "")).upper() not in seen:
        errors.append(f"{label}: key_word {day.get('key_word')!r} is not one of the words")
    quote = day.get("quote", {})
    for field in ("text", "author", "work", "source", "url", "license"):
        if not str(quote.get(field, "")).strip():
            errors.append(f"{label}: quote is missing {field} (add a [day.quote] table)")
    if quote.get("url") and not str(quote["url"]).startswith("https://"):
        errors.append(f"{label}: quote url must start with https://")


def _plan(content, errors):
    """The season's reading plan: {date: reference}. Must be consecutive days."""
    plan = {}
    for i, p in enumerate(content.get("plan", []), 1):
        if not isinstance(p.get("date"), datetime.date) or not str(p.get("reference", "")).strip():
            errors.append(f"plan entry {i}: needs a date and a reference")
        elif p["date"] in plan:
            errors.append(f"plan entry {i}: {p['date']} listed twice")
        else:
            plan[p["date"]] = p["reference"]
    dates = sorted(plan)
    for a, b in zip(dates, dates[1:]):
        if (b - a).days != 1:
            errors.append(f"plan: gap between {a} and {b}")
    if not plan:
        errors.append("plan: add a [[plan]] entry for every day of the season")
    return plan


def _verse_numbers(passage):
    return {int(m) for m in re.findall(r"^\s*(\d+) ", passage, re.M)}


def _cited(clue):
    """Verse numbers a clue points at: 'v. 5', 'vv. 4–5', 'vv. 20, 22'."""
    out = set()
    for group in re.findall(r"\bvv?\. ([\d,–\- ]+)", clue):
        for a, b in re.findall(r"(\d+)(?:\s*[–-]\s*(\d+))?", group):
            out.update(range(int(a), int(b or a) + 1))
    return out


def _has(text, phrase):
    return re.search(rf"\b{re.escape(phrase)}\b", text, re.I) is not None


def _alt_version(day, label, answers, entries, errors, warnings):
    """Check one day of the KJV overlay against the grid already built from the WEB answers.
    The overlay can't add, drop or respell an answer, so the grid never changes."""
    label = f"kjv {label}"
    passage = str(day.get("passage", "")).strip()
    if not passage:
        errors.append(f"{label}: missing passage")
    verses = _verse_numbers(passage)
    clues = day.get("clues", {})
    for a in sorted(set(clues) - answers):
        errors.append(f"{label}: {a} isn't one of this day's answers (the KJV can't change the grid)")
    question = str(day.get("question", "")).strip()
    out = []
    for e in entries:
        a, c = e["answer"], clues.get(e["answer"])
        if c is None:
            errors.append(f"{label}: {a} is in the grid but has no KJV clue")
            continue
        clue, kind = str(c.get("clue", "")).strip(), c.get("kind")
        if not clue:
            errors.append(f"{label}: {a} has no clue")
        if kind not in ALT_KINDS:
            errors.append(f"{label}: {a} kind must be one of {sorted(ALT_KINDS)}")
        if kind == "verse" and not _has(passage, a):
            errors.append(f"{label}: verse answer {a} isn't in the KJV passage (use kind = 'bridge')")
        if kind == "bridge":
            word = str(c.get("kjv_word", "")).strip()
            if not word:
                errors.append(f"{label}: bridge clue for {a} needs kjv_word")
            elif not _has(passage, word):
                errors.append(f"{label}: kjv_word {word!r} for {a} isn't in the KJV passage")
        stray = sorted(_cited(clue) - verses) if verses else []
        if stray:
            errors.append(f"{label}: {a} clue cites v. {', '.join(map(str, stray))}, which isn't in the reading")
        if "Yahweh" in clue:
            warnings.append(f"{label}: {a} clue says Yahweh; the KJV says the LORD")
        out.append({"clue": clue, "kind": kind})
    return {"translation": "KJV", "passage": passage,
            "question": question or None, "clues": out}


def build(content, kjv=None):
    """content: parsed TOML dict; kjv: optional parsed content/kjv.toml.
    Returns (puzzles, warnings); raises ContentError listing every problem."""
    errors, warnings, puzzles, dates = [], [], [], set()
    plan = _plan(content, errors)
    start = min(plan, default=None)
    for n, day in enumerate(content.get("day", []), 1):
        label = f"day {n} ({day.get('date', '?')})"
        before = len(errors)
        _validate(day, label, errors, warnings)
        d = day.get("date")
        if plan and d not in plan:
            errors.append(f"{label}: date is not in the reading plan")
        elif plan and isinstance(d, datetime.date):
            if day.get("reference") != plan[d]:
                errors.append(f"{label}: reference {day.get('reference')!r} doesn't match the plan's {plan[d]!r}")
            week_theme = THEME_ORDER[min((d - start).days // 7, 3)]
            if day.get("theme") != week_theme:
                errors.append(f"{label}: theme should be {week_theme!r} for this week of Advent")
        if day.get("date") in dates:
            errors.append(f"{label}: duplicate date")
        dates.add(day.get("date"))
        if len(errors) > before:
            continue

        words = {w["answer"].upper(): w for w in day["words"]}
        key = day["key_word"].upper()
        size = day.get("size") or (11 if day["date"].weekday() == 6 else 9)
        must = [a for a, w in words.items() if w.get("must")]
        placed = place(list(words), key, size, must)
        missing_must = sorted(set(must) - {p[0] for p in placed})
        if missing_must:
            errors.append(f"{label}: must-have word(s) {', '.join(missing_must)} don't fit; "
                          f"swap other candidates or drop must = true")
            continue
        if len(placed) < MIN_WORDS:
            missing = sorted(set(words) - {p[0] for p in placed})
            errors.append(f"{label}: only {len(placed)} words fit a {size}x{size} grid (need {MIN_WORDS}); "
                          f"unplaced: {', '.join(missing)}. Add or swap candidate words.")
            continue

        rows = max(r + d[0] * (len(w) - 1) for w, r, c, d in placed) + 1
        cols = max(c + d[1] * (len(w) - 1) for w, r, c, d in placed) + 1
        grid = [[None] * cols for _ in range(rows)]
        for w, r, c, d in placed:
            for i, ch in enumerate(w):
                grid[r + d[0] * i][c + d[1] * i] = ch
        starts = sorted({(r, c) for _, r, c, _ in placed})
        num = {p: i + 1 for i, p in enumerate(starts)}
        entries = sorted(
            ({"num": num[(r, c)], "dir": "across" if d == ACROSS else "down", "row": r, "col": c,
              "answer": w, "clue": words[w]["clue"].strip(), "kind": words[w]["kind"], "key": w == key}
             for w, r, c, d in placed),
            key=lambda e: (e["dir"], e["num"]))
        puzzles.append({
            "date": day["date"].isoformat(), "theme": day["theme"], "reference": day["reference"],
            "translation": day["translation"], "passage": day["passage"].strip(), "key_word": key,
            "question": day["question"].strip(), "size": size, "rows": rows, "cols": cols,
            "grid": grid, "entries": entries,
            "quote": {k: day["quote"][k].strip() for k in ("text", "author", "work", "source", "url", "license")},
            "versions": {},
        })
    by_date = {p["date"]: p for p in puzzles}
    answers_by_date = {d.get("date"): {str(w.get("answer", "")).upper() for w in d.get("words", [])}
                       for d in content.get("day", [])}
    seen_alt = set()
    for n, day in enumerate((kjv or {}).get("day", []), 1):
        d = day.get("date")
        label = f"day {n} ({d or '?'})"
        if not isinstance(d, datetime.date) or d.isoformat() not in by_date:
            errors.append(f"kjv {label}: date has no puzzle")
            continue
        if d in seen_alt:
            errors.append(f"kjv {label}: duplicate date")
            continue
        seen_alt.add(d)
        p = by_date[d.isoformat()]
        v = _alt_version(day, label, answers_by_date[d], p["entries"], errors, warnings)
        v["question"] = v["question"] or p["question"]
        if "Yahweh" in v["question"]:
            warnings.append(f"kjv {label}: question says Yahweh; the KJV says the LORD (add a KJV question)")
        p["versions"]["KJV"] = v
    for d in sorted(set(plan) - dates):
        errors.append(f"plan: no [[day]] for {d} (that morning would have no puzzle)")
    if errors:
        raise ContentError("\n".join(errors))
    return sorted(puzzles, key=lambda p: p["date"]), warnings


def main(argv):
    path = ROOT / "content" / "advent.toml"
    kjv_path = ROOT / "content" / "kjv.toml"
    loaded = []
    for f in (path, kjv_path):
        try:
            loaded.append(tomllib.loads(f.read_text()) if f.exists() or f == path else None)
        except (tomllib.TOMLDecodeError, OSError) as e:
            print(f"FAILED:\n{f.relative_to(ROOT)}: {e}", file=sys.stderr)
            return 1
    content, kjv = loaded
    try:
        puzzles, warnings = build(content, kjv)
    except ContentError as e:
        print(f"FAILED:\n{e}", file=sys.stderr)
        return 1
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    for p in puzzles:
        extra = "  +" + ",".join(p["versions"]) if p["versions"] else ""
        print(f"{p['date']}  {p['rows']}x{p['cols']}  {len(p['entries'])} words  key={p['key_word']}{extra}")
    if "--check" not in argv:
        (ROOT / "site" / "puzzles.json").write_text(json.dumps(puzzles, indent=1))
        print(f"wrote site/puzzles.json ({len(puzzles)} days)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
