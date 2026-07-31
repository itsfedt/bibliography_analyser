# Publication Analyser

## Overview
Desktop tool for researchers analysing bibliographic datasets (Excel, CSV, or ODS). Upload a table, review an overview dashboard, explore counts and trends from a sidebar, build a co-author network, and export results to PDF, Excel, PNG, or edge CSV.

## Features
- Clean workspace shell: top bar, analysis sidebar, contextual year filter
- Overview dashboard after upload (KPIs + year chart)
- Publications, types, sources, DOI coverage, year trends
- Top authors & keywords with ranking charts
- Co-author network (Top N / min edge weight) with side edge list
- Collaboration summary cards
- Year-range filter applied across analyses
- Export PDF, Excel, network PNG, and co-author edges CSV

## Project layout
| Path | Role |
|------|------|
| `app.py` | CustomTkinter UI shell |
| `analysis.py` | Data model and aggregates |
| `network.py` | Co-author graph, metrics, plotting |
| `data_io.py` | File loading and column validation/aliases |
| `export_reports.py` | PDF and Excel export |
| `pages.py` | Sidebar / Analyse menu registry |
| `tests/` | Sample fixtures and unit tests |

## Expected columns
The loader accepts these canonical headers (case-insensitive). Common aliases are mapped automatically:

| Canonical column | Example aliases |
|------------------|-----------------|
| Publication Type | `Pub Type` |
| Authors | `Author` |
| Article Title | `Title` |
| Source Title | `Journal`, `Source Title (Full)` |
| Author Keywords | `Keywords` |
| Keywords Plus | |
| Document Type | `Doc Type` |
| Publication Year | `Year`, `PY` |
| ISSN | |
| DOI | |
| Number of Pages | `Pages` |
| Source | |

Author names are matched exactly after delimiter splitting (`;`, `.,`, or `,`). Inconsistent spellings appear as separate network nodes.

## Requirements
- Python 3.10+ (tested with 3.14)
- Dependencies in `requirements.txt` (includes `networkx`)

## Installation and Setup

### 1. Clone the repository
```bash
git clone https://github.com/tantchou/Bib_analyser.git
cd Bib_analyser
```

### 2. Create a virtual environment (recommended)

**Windows**
```bash
python -m venv .venv
.venv\Scripts\activate
```

**Linux / macOS**
```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt -r requirements-dev.txt
```

### 4. Run the application
```bash
python app.py
```

### 5. Run tests, coverage, and lint
```bash
pytest --cov
ruff check .
pip-audit -r requirements.txt
```

Coverage is enforced at **≥ 75%** for core modules (`analysis`, `data_io`, `export_reports`, `network`, `pages`). The Tk UI module `app.py` is excluded from the coverage gate.

## Continuous integration
GitHub Actions (`.github/workflows/ci.yml`) runs on pushes and pull requests to `main`/`master`:

- **Lint** — Ruff
- **Tests** — pytest + coverage on Python 3.10 and 3.12
- **Security** — `pip-audit` on runtime dependencies; Dependency Review on pull requests

Dependabot (`.github/dependabot.yml`) opens weekly PRs for pip and GitHub Actions updates.

## Usage
1. Launch the app — you see a focused welcome screen with Upload.
2. Upload a bibliographic `.xlsx`, `.csv`, or `.ods` file.
3. Land on **Overview** for KPI cards and a year chart.
4. Use the left **Analyses** sidebar to open detailed views.
5. Optionally set **Year from** / **Year to** and **Apply filter**.
6. On **Co-author network**, adjust Top N / min weight and **Update graph**.
7. Use **Export** (or File menu) for PDF, Excel, edges CSV, or network PNG.

## Contact
Questions or feedback: franck.tantchou-djangang@stud.uni-due.de
