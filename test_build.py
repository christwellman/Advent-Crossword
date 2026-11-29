import tomllib
from pathlib import Path

import pytest

import build as build_module
from build import MAX_WORDS, MIN_WORDS, ContentError, build

DAY = """
[[plan]]
date = 2026-12-01
reference = "Isaiah 40:31"

[[day]]
date = 2026-12-01
theme = "hope"
reference = "Isaiah 40:31"
translation = "KJV"
key_word = "WAIT"
question = "What are you waiting for?"
passage = "They that wait upon the LORD shall renew their strength; they shall mount up with wings as eagles; they shall run, and not be weary; and they shall walk, and not faint."
words = [
  { answer = "WAIT", kind = "verse", clue = "They that ___ upon the LORD" },
  { answer = "STRENGTH", kind = "verse", clue = "Shall renew their ___" },
  { answer = "WINGS", kind = "verse", clue = "Mount up with ___ as eagles" },
  { answer = "EAGLES", kind = "verse", clue = "Wings as ___" },
  { answer = "RUN", kind = "verse", clue = "They shall ___ and not be weary" },
  { answer = "WEARY", kind = "verse", clue = "Run, and not be ___" },
  { answer = "WALK", kind = "verse", clue = "They shall ___ and not faint" },
  { answer = "FAINT", kind = "verse", clue = "Walk, and not ___" },
  { answer = "RENEW", kind = "verse", clue = "Shall ___ their strength" },
  { answer = "HOPE", kind = "reflection", clue = "Advent week one word" },
]
[day.quote]
text = "A quote."
author = "Someone"
work = "A Work 1"
source = "A public-domain edition"
url = "https://example.org/q"
license = "Public domain"
"""


def run(text):
    return build(tomllib.loads(text))


def test_grid_and_entries_agree():
    (p,), _ = run(DAY)
    assert MIN_WORDS <= len(p["entries"]) <= MAX_WORDS
    assert p["rows"] <= p["size"] and p["cols"] <= p["size"]
    covered = set()
    for e in p["entries"]:
        dr, dc = (0, 1) if e["dir"] == "across" else (1, 0)
        for i, ch in enumerate(e["answer"]):
            r, c = e["row"] + dr * i, e["col"] + dc * i
            assert p["grid"][r][c] == ch
            covered.add((r, c))
    letters = {(r, c) for r, row in enumerate(p["grid"]) for c, ch in enumerate(row) if ch}
    assert letters == covered
    assert [e["answer"] for e in p["entries"] if e["key"]] == ["WAIT"]


def test_deterministic():
    assert run(DAY) == run(DAY)


@pytest.mark.parametrize("old, new, message", [
    ('clue = "They shall ___ and not be weary"', 'clue = ""', "RUN has no clue"),
    ('answer = "WALK"', 'answer = "WALK2"', "letters only"),
    ('theme = "hope"', 'theme = "dread"', "theme must be"),
    ('key_word = "WAIT"', 'key_word = "ZEBRA"', "key_word"),
    ('reference = "Isaiah 40:31"\n\n[[day]]', 'reference = "Isaiah 40:30"\n\n[[day]]', "doesn't match the plan"),
    ('theme = "hope"', 'theme = "joy"', "theme should be 'hope'"),
    ('author = "Someone"', 'author = ""', "quote is missing author"),
    ('license = "Public domain"', 'license = ""', "quote is missing license"),
])
def test_bad_content_fails_naming_the_day(old, new, message):
    with pytest.raises(ContentError, match=message) as e:
        run(DAY.replace(old, new))
    assert "2026-12-01" in str(e.value)


def test_too_few_words_fail():
    few = DAY.split("words = [")[0] + 'words = [{ answer = "WAIT", kind = "verse", clue = "x" }, { answer = "WALK", kind = "verse", clue = "y" }]\n[day.quote]' + DAY.split("[day.quote]")[1]
    with pytest.raises(ContentError, match="only 2 words fit"):
        run(few)


def test_verse_answer_missing_from_passage_warns():
    _, warnings = run(DAY.replace("They shall ___ and not faint", "x").replace('answer = "WALK"', 'answer = "STROLL"'))
    assert any("STROLL" in w for w in warnings)


def test_plan_gap_fails():
    gap = DAY.replace('[[plan]]', '[[plan]]\ndate = 2026-11-28\nreference = "Isaiah 1:1"\n\n[[plan]]', 1)
    gap = gap.replace('date = 2026-11-28', 'date = 2026-11-29')
    with pytest.raises(ContentError, match="gap between"):
        run(gap)


def test_must_words_are_placed():
    (p,), _ = run(DAY.replace('{ answer = "FAINT",', '{ answer = "FAINT", must = true,'))
    assert "FAINT" in [e["answer"] for e in p["entries"]]


def test_real_content_builds():
    build(tomllib.loads((Path(__file__).parent / "content" / "advent.toml").read_text()))



def test_plan_date_without_a_day_fails():
    extra = DAY.replace('[[plan]]', '[[plan]]\ndate = 2026-12-02\nreference = "Isaiah 40:30"\n\n[[plan]]', 1)
    with pytest.raises(ContentError, match="no \\[\\[day\\]\\] for 2026-12-02"):
        run(extra)


def test_bad_toml_reports_cleanly(tmp_path, monkeypatch, capsys):
    (tmp_path / "content").mkdir()
    (tmp_path / "content" / "advent.toml").write_text("[[day]\n")
    monkeypatch.setattr(build_module, "ROOT", tmp_path)
    assert build_module.main(["--check"]) == 1
    assert "FAILED" in capsys.readouterr().err


def test_puzzles_json_has_what_the_page_reads():
    puzzles, _ = build(tomllib.loads((Path(__file__).parent / "content" / "advent.toml").read_text()))
    for p in puzzles:
        assert set(p) == {"date", "theme", "reference", "translation", "passage", "key_word", "question",
                          "size", "rows", "cols", "grid", "entries", "quote"}
        assert set(p["quote"]) == {"text", "author", "work", "source", "url", "license"}
        for e in p["entries"]:
            assert set(e) == {"num", "dir", "row", "col", "answer", "clue", "kind", "key"}
    dates = [p["date"] for p in puzzles]  # the page derives the season from this list
    assert dates == sorted(dates) and len(set(p["theme"] for p in puzzles)) == 4
