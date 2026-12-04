"""P2: evidence cross-links.

A finding ID shown in the score breakdown or cited in the AI review links to
the card that shows that finding, in both the HTML report and the demo. IDs the
board does not have are left as plain text, and nothing inside a tag changes."""

import re
from pathlib import Path

from app.analysis import run_all_checks
from app.analysis.scoring import score as compute_score
from app.parser.kicad_project import find_project_files, parse_board
from app.reports import html_report, interactive_report
from app.reports.html_report import finding_anchor, link_finding_ids

BOARD_DIR = Path(__file__).resolve().parents[2] / "examples" / "stm32_usb_dev"
AI_TEXT = "## Summary\n\nFix **PWR-001** first. RTE-004 is low weight. XYZ-999 is not a real finding.\n"


def _review():
    board = parse_board(find_project_files(BOARD_DIR)["pcb"], BOARD_DIR)
    issues = run_all_checks(board)
    return board, issues, compute_score(issues)


def test_report_breakdown_rows_link_to_existing_cards():
    board, issues, score = _review()
    html = html_report.render(board, issues, score)
    card_ids = set(re.findall(r'<article class="finding" id="([^"]+)"', html))
    targets = re.findall(r'<td class="nowrap"><a href="#([^"]+)">', html)
    assert targets and set(targets) <= card_ids


def test_report_ai_review_links_cited_ids_and_leaves_unknown_ones():
    board, issues, score = _review()
    html = html_report.render(board, issues, score, ai_review=AI_TEXT)
    assert f'<a class="id-link" href="#{finding_anchor("PWR-001")}">PWR-001</a>' in html
    # RTE-004 is grouped with RTE-001..006, so it points at the group card.
    assert f'<a class="id-link" href="#{finding_anchor("RTE-001")}">RTE-004</a>' in html
    assert "XYZ-999" in html and 'href="#finding-XYZ-999"' not in html


def test_demo_links_breakdown_and_ai_ids_to_findings():
    board, issues, score = _review()
    html = interactive_report.render(board, issues, score, ai_review=AI_TEXT)
    indexed = set(" ".join(re.findall(r'data-ids="([^"]+)"', html)).split())
    assert {i.id for i in issues} <= indexed
    # Skip the JavaScript template that builds the same attribute at runtime.
    opened = {v for v in re.findall(r'data-open-finding="([^"]+)"', html) if re.fullmatch(r'[A-Z]+-\d+', v)}
    assert {"PWR-001", "RTE-004"} <= opened
    assert opened <= indexed
    assert 'data-open-finding="XYZ-999"' not in html


def test_ids_inside_tags_are_not_rewritten():
    _, issues, _ = _review()
    html = '<p title="PWR-001">see PWR-001</p>'
    out = link_finding_ids(html, issues, lambda i, t: f"[{i}]")
    assert out == '<p title="PWR-001">see [PWR-001]</p>'
