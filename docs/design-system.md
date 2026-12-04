# Design system

The visual rules for every PCBInsight surface: the project site (`docs/index.html`), the interactive demo (`docs/try-it-demo.html`), the downloadable HTML report (`backend/app/reports/html_report.py`), the dashboard (`frontend/src`) and the architecture diagram. The PDF (`backend/app/reports/pdf_report.py`) is a printed document on white paper and follows the same rules for type and colour meaning, not the dark palette. Engineering rationale lives in `DESIGN.md`; this file is only about how things look.

The aim is a plain engineering tool, not a product launch page: the numbers and the reasoning are the content, and nothing on the page is decoration.

## Palette

Neutral black, grey and white. There is no brand accent colour.

| Token | Value | Use |
|---|---|---|
| `--bg` | `#0f0f0f` | Page background |
| `--surface` / `--panel` | `#161616` | Cards, panels, sidebar |
| `--surface-alt` / `--panel2` | `#1d1d1d` | Hover and nested surfaces, selected nav item |
| `--border` / `--line` | `#2b2b2b` | Borders and dividers |
| `--text` | `#e6e6e6` | Body text |
| `--text-muted` / `--muted` | `#a0a0a0` | Secondary text, captions |
| `--dim` | `#6e6e6e` | Tertiary text |

Primary buttons are light grey (`#e6e6e6` or Tailwind `neutral-100`) with near-black text; secondary buttons are the surface colour with a border. Focus rings are light grey. The dashboard uses the matching Tailwind `neutral` scale.

Colour carries meaning and is used only where it does:

| Meaning | Colour |
|---|---|
| Critical | `#ff5d5d` |
| High | `#ff7b72` |
| Medium | `#f0883e` |
| Low | `#e3b341` |
| Info / not evaluated | `#8b96a5` |
| Score 90 and up | `#3fb98a` |
| Score 75 to 89 | `#e3b341` |
| Score 50 to 74 | `#f0883e` |
| Score below 50 | `#ff7b72` |

Severity and score colours are defined once in `backend/app/reports/html_report.py` and `theme.py` (the dashboard mirrors them in `frontend/src/severity.ts`). Copper layers in the board view keep KiCad's usual layer colours so the map reads like the CAD tool. Purple, teal and other accent colours are not used.

## Type

One typeface: the system sans stack, `"Segoe UI", system-ui, -apple-system, Roboto, "Helvetica Neue", Arial, sans-serif`. Monospace (`ui-monospace, "Cascadia Mono", Consolas, Menlo, monospace`) is used only for code, file names and finding IDs. No web fonts are loaded.

## Layout

- The site and the demo use a fixed left sidebar with grouped sections and show one section at a time, with previous / next links at the bottom. On narrow screens the sidebar becomes a top menu.
- Content width is about 880 px for reading.
- Cards have a 1 px border, a small radius and no shadow.

## Writing

- First person and plain wording. Say what the tool does and does not do; no marketing claims.
- No em dashes.
- Use the same terms everywhere: "rule weight" (not confidence), "finding", "N/A" for an area with no checks, "AI review" for the optional LLM text. The known-limits list and the N/A wording come from one file, `backend/app/reports/coverage.py`, and a test checks that every surface shows them.
- Screenshots and demo output are real captures from the tool, never mockups.
