# Advent Crossword

A daily mini crossword for Advent (Nov 29 – Dec 24, 2026), built from the public-domain World English Bible (WEB), with each reading linked to Bible Gateway and paired with a short public-domain quotation from writers like Spurgeon, Maclaren and Andrew Murray. The full 26-day reading plan is at the top of `content/advent.toml`.

- **Add or edit a day:** edit `content/advent.toml` (format notes at the top of the file).
- **Check your edits:** `python3 build.py --check`
- **Preview locally:** `python3 build.py && python3 -m http.server -d site`, then open
  `http://localhost:8000/?date=2026-12-05` (the `?date=` override shows any day as "today").
- **Tests:** `python3 -m pytest -q`
- **Deploy:** push to `main`; GitHub Actions validates, builds and publishes `site/` to GitHub Pages.

No dependencies beyond Python 3.11+ (stdlib `tomllib`) and pytest for tests.
