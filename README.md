# PCBInsight AI

### Design review for KiCad boards that shows its work

[![Tests](https://github.com/CyrilKafle/PCBInsight-AI/actions/workflows/tests.yml/badge.svg)](https://github.com/CyrilKafle/PCBInsight-AI/actions/workflows/tests.yml)
[![Python 3.12](https://img.shields.io/badge/python-3.12-555.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-555.svg)](LICENSE)
[![Site](https://img.shields.io/badge/site-cyrilkafle.github.io%2FPCBInsight--AI-555.svg)](https://cyrilkafle.github.io/PCBInsight-AI/)

**[Project site](https://cyrilkafle.github.io/PCBInsight-AI/)** · **[Check your own board](https://cyrilkafle.github.io/PCBInsight-AI/check.html)** (runs in the browser, nothing uploaded) · **[Demo report](https://cyrilkafle.github.io/PCBInsight-AI/try-it-demo.html)** · **[Check catalog](https://cyrilkafle.github.io/PCBInsight-AI/#checks)**

PCBInsight reads a KiCad `.kicad_pcb` file, runs 28 deterministic engineering checks on it, and gives the board a 0 to 100 score with the reasoning behind every point. Each finding comes with a severity, the engineering principle involved, a suggested fix and its location on the board. An optional LLM layer can then explain the results in plain language, but it only receives a summary of the findings and never the board itself, and every finding ID it cites is checked in code.

It does not replace KiCad's Design Rule Check. DRC checks clearances and connectivity against fixed rules; PCBInsight looks one level up, at things a reviewer would raise in a design review, such as a thin power trace, a decoupling capacitor placed too far from its chip, or a clock net that is too long.

## Status

v1.1 on `master`: the deterministic engine, scoring, reports, dashboard and CLI are complete and tested. The project site can run the same engine on your own board in the browser (Python via Pyodide), so the file never leaves your computer; the dashboard and the optional AI review run locally. See [`CHANGELOG.md`](CHANGELOG.md) for what changed in each release.

## What it does

1. **Parse.** A custom S-expression parser reads the `.kicad_pcb` file into a board model: components, nets, traces, vias, copper pours and the board outline. It has no KiCad or `pcbnew` dependency. Anything it skips or approximates (copper arcs, a curved outline, an untested file version) is reported on the board. See [`docs/SUPPORTED.md`](docs/SUPPORTED.md).
2. **Check.** 28 checks across 9 categories: routing, power, ground, differential pairs, decoupling, placement, manufacturability, thermal and signal integrity. Each check has named thresholds and is tested on a board that should trip it and one that should not.
3. **Score.** Each finding takes `severity points × rule weight` off its area. The overall score is the mean of the areas that have checks; Documentation has none yet, so it shows N/A and is left out. Every report lists each deduction so the score can be checked by hand.
4. **Explain (optional).** The LLM receives a structured digest of the findings, never raw geometry. Its text must cite real finding IDs; a review that cites an unknown ID or is cut off gets one repair attempt and is otherwise withheld, and the deterministic results are shown either way.
5. **Report.** A local dashboard (board view, charts, searchable findings, chat about the board), a self-contained HTML report and a PDF.

**Rule weight** is a number from 0 to 1 that I set by hand for each rule to say how reliable it is. It is not a measured probability. Findings below 0.5 are worded as possibilities and marked "check by hand".

## Screenshots

Captured from the dashboard running on `examples/stm32_usb_dev`, a synthetic 4-layer test board. Not mockups.

<table>
<tr>
<td width="50%"><img src="docs/images/screenshots/score-and-ai-review.png" alt="Overall score, area scores and the AI review"></td>
<td width="50%"><img src="docs/images/screenshots/board-view.png" alt="Board view with finding markers"></td>
</tr>
<tr>
<td width="50%"><img src="docs/images/screenshots/issue-detail.png" alt="An expanded finding with why it matters, the principle, a suggested fix and the rule weight"></td>
<td width="50%"><img src="docs/images/screenshots/ai-chat.png" alt="Chat panel answering a question about the board"></td>
</tr>
</table>

## Architecture

![Architecture diagram](docs/images/architecture.png)

```
backend/    FastAPI service and CLI: parser, checks, scoring, LLM layer, HTML and PDF reports
frontend/   React + TypeScript + Tailwind dashboard
examples/   Validation corpus: 10 boards, each written to test something specific
docs/       Project site, in-browser checker, demo report, architecture and validation notes
```

Design rationale and the full catalogue of checks: [`DESIGN.md`](DESIGN.md). Why the main architectural decisions were made: [`docs/ENGINEERING_DECISIONS.md`](docs/ENGINEERING_DECISIONS.md). How the engine and the LLM layer are validated: [`docs/VALIDATION.md`](docs/VALIDATION.md).

## By the numbers

Counted from the code at this commit.

| | |
|---|---|
| Check categories | 9 |
| Deterministic checks | 28 |
| Backend tests (all passing) | 276 |
| Python in `backend/app/` | about 5,400 lines |
| Python in `backend/tests/` | about 2,900 lines |
| Validation corpus | 10 synthetic boards, each with its exact expected findings pinned in tests |
| KiCad / `pcbnew` dependencies | 0 |
| Input | KiCad `.kicad_pcb` (one board per project) |
| Interfaces | CLI (one board or a folder of boards) and a local web dashboard |
| Reports | Self-contained HTML, PDF, interactive demo page |

## Known limits

- The score has no pass threshold. It summarizes deductions and is not a certification.
- Rule weights are hand-set, not calibrated against labelled boards.
- Manufacturability covers trace width, annular ring and via density only.
- Only the layout is analyzed: schematics, netlists, pad shapes and copper arcs are not read.
- Every board in the corpus is synthetic. No real or manufactured board has been reviewed yet.

## Running it

```sh
cd backend
pip install -r requirements.txt

# One board -> simple_board_report.html
python -m app.cli review ../examples/simple_board

# Every board in a folder -> reports/<board>/report.html plus reports/summary.html
python -m app.cli review path/to/boards/ --out reports/

# Also write the optional LLM explanation. First copy backend/.env.example to
# backend/.env and fill it in (API key or `ant auth login`, model ID). .env is never committed.
python -m app.cli review ../examples/simple_board --ai

# Install as a `pcbinsight` command
pip install -e .
pcbinsight review ../examples/simple_board

# Tests
python -m pytest -q
```

```sh
# Dashboard (local only)
cd backend && uvicorn app.main:app --port 8000      # terminal 1
cd frontend && npm install && npm run dev            # terminal 2, then open http://localhost:5173
```

## License

MIT. See [`LICENSE`](LICENSE).
