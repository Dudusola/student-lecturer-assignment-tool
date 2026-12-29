# Student–Lecturer Assignment Tool

A web app that turns a student list and a lecturer list into a fair, field-matched supervision list,
set like a published allocation list: **drop two files → publish → fix anything circled → export.**

**Live:** https://supervision-list.pages.dev — everything runs in your browser (Python via Pyodide),
so no file is ever uploaded. The first visit downloads about 20 MB of Python libraries; later visits use the cache.

## Features

- **Any common file:** CSV (comma, semicolon or tab), Excel `.xlsx`, or Word `.docx` (first table).
- **Automatic column detection:** *Name / Full name*, *Matric / Reg No / Student ID*,
  *Field / Department / Specialization*, *Max_Students / Capacity* are recognised; you can override them.
- **Smart match (ML):** each student's field is scored against each lecturer's specializations using
  character n-gram TF-IDF vectors (numpy) with acronym expansion, so `AI` ↔ *Artificial Intelligence*,
  `HCI` ↔ *Human-Computer Interaction* and typos like *Machine learnig* still match. The Hungarian algorithm
  then maximizes the number of eligible placements and optimizes field similarity with a workload penalty.
  Scores are lexical similarity, not a calibrated measure of supervision quality; ambiguous acronyms are not guessed.
- **Random (balanced):** even random split when fields don't matter.
- **Limits:** per-lecturer `Max_Students` from the file, a global maximum, or an automatic even split.
  Optional *minimum match* leaves a student unassigned if no eligible match is available; missing field data cannot satisfy a positive minimum. Capacity values must be whole numbers from 1 to 2,000 (blank uses the default).
- **Review & edit:** every lecturer is a column with an exact load bar; weak matches are circled, partial ones
  underlined. Click a name to move that student (choices ranked by match, with each lecturer's load; full lecturers are disabled); click a
  lecturer to focus their column; search by name or matric number.
- **Exports:** Excel (with workload sheet), PDF and Word (grouped by lecturer), CSV, or print the page directly.
- **Try it instantly:** built-in sample data and downloadable templates.

## Run locally

```bash
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt   # macOS/Linux: .venv/bin/pip
.venv/Scripts/python build.py                   # writes the static site to dist/
.venv/Scripts/python -m http.server -d dist 8000
```

Then open http://localhost:8000.

## Deploy (Cloudflare Pages, free)

```bash
python build.py
wrangler pages deploy dist --project-name supervision-list --branch main
```

`dist/` is plain static files: `web/`, our `utils/` code zipped for Pyodide, and four pure-Python wheels
Pyodide doesn't ship (openpyxl, et-xmlfile, python-docx, reportlab). Pyodide itself and numpy, pandas,
scipy and lxml come from the jsDelivr Pyodide CDN. Security headers live in `web/_headers`.

## Tests

Run `python -m pytest -q` for the Python regression suite, and `node --check web/app.js` for JavaScript syntax.
To test the frontend with synthetic data, install Playwright (`npm install --no-save playwright`, `npx playwright install chromium`) and run `python -m http.server 8765 -d dist` and `node tests/browser-smoke.cjs` in separate terminals. The browser test mocks Pyodide, so it tests UI behavior independently of CDN availability.

The development workflow builds the site and checks both the Python and browser layers on pushes and pull requests.

## Limits and review

The tool supports up to 2,000 students and 300 lecturers. Large, unusually permissive capacity settings or extremely diverse topic vocabularies may exceed a browser memory guard; the application reports this instead of silently truncating capacity. Reconfigure limits or split the cohort. Match scores are decision-support signals; review the proposed allocation before circulation. Changing an input list or rule clears the previous result.

## Security

- Uploads are limited to 5 MB and 2,000 rows; Excel/Word files are checked for zip bombs before parsing.
- Files never leave the user's computer: parsing, matching and exports all run in the browser.
- Exported CSV/Excel cells that start with `= + - @` are escaped to block spreadsheet formula injection.
- User data is never rendered as HTML; PDF text is escaped.
- Strict Content-Security-Policy (scripts only from this site and the pinned Pyodide CDN, no inline
  scripts), `nosniff`, no referrer, no framing (`web/_headers`).

## Project layout

```
build.py               builds dist/ for Cloudflare Pages
web/                   frontend (index.html, styles.css, tokens.css, app.js, _headers)
utils/service.py       the operations the page calls through Pyodide
utils/file_reader.py   safe file parsing + column detection
utils/matcher.py       field similarity (TF-IDF + acronym expansion)
utils/assigner.py      optimal assignment with capacities
utils/reports.py       Excel / PDF / Word / CSV export
utils/samples.py       sample data and templates
tests/                 pytest suite
```
