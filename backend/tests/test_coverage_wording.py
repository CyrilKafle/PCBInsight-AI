"""P2: the coverage wording is the same on every surface.

app/reports/coverage.py is the single source. The HTML report, the try-it
demo, the PDF and the /api/review payload must all carry every known-limit
line, and the dashboard must use the same N/A strings."""

from html import escape
from pathlib import Path

from fastapi.testclient import TestClient

from app.analysis import run_all_checks
from app.analysis.scoring import score as compute_score
from app.main import app
from app.parser.kicad_project import find_project_files, parse_board
from app.reports import html_report, interactive_report, pdf_report
from app.reports.coverage import KNOWN_LIMITS, NA_LABEL, NA_SENTENCE, NA_TITLE

ROOT = Path(__file__).resolve().parents[2]
BOARD_DIR = ROOT / "examples" / "stm32_usb_dev"


def _review():
    board = parse_board(find_project_files(BOARD_DIR)["pcb"], BOARD_DIR)
    issues = run_all_checks(board)
    return board, issues, compute_score(issues)


def test_html_report_lists_every_known_limit():
    board, issues, score = _review()
    html = html_report.render(board, issues, score)
    for line in KNOWN_LIMITS:
        assert escape(line) in html
    assert NA_LABEL in html


def test_demo_lists_every_known_limit():
    board, issues, score = _review()
    html = interactive_report.render(board, issues, score)
    for line in KNOWN_LIMITS:
        assert escape(line) in html
    assert NA_LABEL in html and NA_SENTENCE in html


def test_pdf_lists_every_known_limit(monkeypatch):
    captured = []
    real = pdf_report._known_limits

    def spy(styles):
        flowables = real(styles)
        captured.extend(flowables)
        return flowables

    monkeypatch.setattr(pdf_report, "_known_limits", spy)
    board, issues, score = _review()
    assert pdf_report.render(board, issues, score)[:4] == b"%PDF"
    text = " ".join(getattr(f, "text", "") for f in captured)
    assert "Known limits" in text
    for line in KNOWN_LIMITS:
        assert escape(line) in text, line


def test_api_sends_the_known_limits_to_the_dashboard():
    files = [
        ("files", (p.name, p.read_bytes(), "application/octet-stream"))
        for p in BOARD_DIR.iterdir()
        if p.suffix == ".kicad_pcb"
    ]
    response = TestClient(app).post("/api/review", files=files)
    assert response.status_code == 200
    assert response.json()["known_limits"] == list(KNOWN_LIMITS)


def test_dashboard_uses_the_same_na_strings():
    source = (ROOT / "frontend" / "src" / "components" / "ScoreCards.tsx").read_text(encoding="utf-8")
    for text in (NA_LABEL, NA_TITLE, NA_SENTENCE):
        assert f'"{text}"' in source
