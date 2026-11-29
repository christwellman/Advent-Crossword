"""Build Advent puzzles: content/advent.toml -> site/puzzles.json.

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


def build(content):
    """content: parsed TOML dict. Returns (puzzles, warnings); raises ContentError listing every problem."""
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
        })
    for d in sorted(set(plan) - dates):
        errors.append(f"plan: no [[day]] for {d} (that morning would have no puzzle)")
    if errors:
        raise ContentError("\n".join(errors))
    return sorted(puzzles, key=lambda p: p["date"]), warnings


def main(argv):
    path = ROOT / "content" / "advent.toml"
    try:
        puzzles, warnings = build(tomllib.loads(path.read_text()))
    except (tomllib.TOMLDecodeError, OSError) as e:
        print(f"FAILED:\n{path.relative_to(ROOT)}: {e}", file=sys.stderr)
        return 1
    except ContentError as e:
        print(f"FAILED:\n{e}", file=sys.stderr)
        return 1
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    for p in puzzles:
        print(f"{p['date']}  {p['rows']}x{p['cols']}  {len(p['entries'])} words  key={p['key_word']}")
    if "--check" not in argv:
        (ROOT / "site" / "puzzles.json").write_text(json.dumps(puzzles, indent=1))
        print(f"wrote site/puzzles.json ({len(puzzles)} days)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
