"""Renders the design review as a professional PDF via ReportLab.

Content mirrors the HTML report (app/reports/html_report.py); rather than
duplicate the chart drawing and the score-color band logic, this module reuses
html_report's matplotlib chart renderers and app/reports/theme.py's
`score_color` -- theme.py is the single source of truth for how a score maps
to a color, and html_report stays the source of truth for how the
subscore/severity charts look. Only the page layout is PDF-specific."""

from __future__ import annotations

import base64
import io
import re
from collections import Counter
from datetime import datetime, timezone
from html import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.models.board import Board
from app.models.issue import EngineeringScore, Issue
from app.analysis.scoring import top_findings
from app.reports.coverage import KNOWN_LIMITS, NA_LABEL
from app.reports.html_report import overall_note, render_severity_chart, render_subscore_chart
from app.reports.theme import SEVERITY_COLORS, SEVERITY_ORDER, score_color

# Figure aspect ratios (figsize in html_report), used to size the embedded
# chart images without distorting them.
_SUBSCORE_ASPECT = 5.5 / 3.2
_SEVERITY_ASPECT = 4.2 / 3.2


def render(board: Board, issues: list[Issue], score: EngineeringScore, ai_review: str | None = None) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=LETTER,
        title=f"{board.name} - PCB Design Review Report",
        author="PCBInsight AI",
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )
    styles = _styles()
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    severity_counts = Counter(issue.severity for issue in issues)

    story: list = []
    story += _header(board, score, generated_at, styles)
    story += _executive_summary(board, issues, score, severity_counts, styles)
    story += _input_limitations(board, styles)
    story += _scores(score, styles)
    story += _charts(score, severity_counts)
    story += _statistics(board, styles)
    story += _issues(issues, styles)
    story += _ai_review(ai_review, styles)
    story += _known_limits(styles)

    doc.build(story, onFirstPage=_footer, onLaterPages=_footer)
    return buffer.getvalue()


def _footer(canvas, doc) -> None:
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(colors.HexColor("#57606a"))
    canvas.drawString(0.75 * inch, 0.5 * inch, "PCBInsight AI - PCB Design Review")
    canvas.drawRightString(LETTER[0] - 0.75 * inch, 0.5 * inch, f"Page {doc.page}")
    canvas.restoreState()


def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle("title", parent=base["Title"], fontSize=20, spaceAfter=2, alignment=0),
        "score": ParagraphStyle("score", parent=base["Heading2"], fontSize=18, alignment=2),
        "subtitle": ParagraphStyle("subtitle", parent=base["Normal"], fontSize=9, textColor=colors.HexColor("#57606a")),
        "h2": ParagraphStyle("h2", parent=base["Heading2"], fontSize=13, spaceBefore=14, spaceAfter=6),
        "body": ParagraphStyle("body", parent=base["Normal"], fontSize=10, leading=14),
        "cell": ParagraphStyle("cell", parent=base["Normal"], fontSize=8, leading=11),
        "cellHead": ParagraphStyle("cellHead", parent=base["Normal"], fontSize=8, leading=11, textColor=colors.white),
        "muted": ParagraphStyle("muted", parent=base["Normal"], fontSize=9, textColor=colors.HexColor("#57606a")),
    }


def _section_title(text: str, styles: dict) -> list:
    return [
        Paragraph(text, styles["h2"]),
        HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#d0d7de"), spaceAfter=6),
    ]


def _header(board: Board, score: EngineeringScore, generated_at: str, styles: dict) -> list:
    color = colors.HexColor(score_color(score.overall))
    left = [
        Paragraph("PCB Design Review Report", styles["title"]),
        Paragraph(f"{escape(board.name)} &middot; generated {escape(generated_at)}", styles["subtitle"]),
    ]
    score_cell = Paragraph(f'<font color="{score_color(score.overall)}"><b>{score.overall}</b>/100</font>', styles["score"])
    table = Table([[left, score_cell]], colWidths=[5.2 * inch, 1.8 * inch])
    table.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                ("LINEBELOW", (0, 0), (-1, -1), 1.5, color),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    return [table, Spacer(1, 12)]


def _executive_summary(
    board: Board, issues: list[Issue], score: EngineeringScore, severity_counts: Counter, styles: dict
) -> list:
    counts_line = (
        ", ".join(f"{severity_counts[sev]} {sev.value}" for sev in SEVERITY_ORDER if severity_counts[sev])
        or "no issues found"
    )
    text = (
        f"This board scored <b>{score.overall}/100</b> overall across {len(board.components)} components "
        f"and {len(board.nets)} nets. The deterministic engineering-check engine raised {len(issues)} "
        f"issue(s): {escape(counts_line)}. {escape(overall_note(score))}"
    )
    out = _section_title("Executive Summary", styles)
    top, total = top_findings(issues)
    if top:
        sev = top[0].severity.value
        lines = "<br/>".join(f"<b>{escape(i.id)}</b> {escape(i.summary)}" for i in top)
        more = f"<br/>and {total - len(top)} more {escape(sev)}" if total > len(top) else ""
        out.append(Paragraph(f"<b>Most severe: {total} {escape(sev)}</b><br/>{lines}{more}", styles["body"]))
        out.append(Spacer(1, 6))
    return out + [Paragraph(text, styles["body"])]


def _input_limitations(board: Board, styles: dict) -> list:
    if not board.limitations:
        return []
    lines = "<br/>".join(f"&bull; {escape(note)}" for note in board.limitations)
    return [Spacer(1, 6), Paragraph(f"<b>Input limitations for this board</b><br/>{lines}", styles["body"])]


def _scores(score: EngineeringScore, styles: dict) -> list:
    cells = [
        Paragraph(
            f'<para align="center"><font size="13" color="{score_color(s.score)}"><b>{s.score}</b></font><br/>'
            f'<font size="7" color="#57606a">{escape(s.category)}</font></para>'
            if s.evaluated
            else f'<para align="center"><font size="11" color="#8b96a5"><b>N/A</b></font><br/>'
            f'<font size="7" color="#57606a">{escape(s.category)}<br/>{NA_LABEL}</font></para>',
            styles["cell"],
        )
        for s in score.subscores
    ]
    # Lay subscores out in rows of up to 4 badges.
    per_row = 4
    rows = [cells[i : i + per_row] for i in range(0, len(cells), per_row)]
    for row in rows:
        while len(row) < per_row:
            row.append("")
    table = Table(rows, colWidths=[1.6 * inch] * per_row)
    table.setStyle(
        TableStyle(
            [
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d0d7de")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    return _section_title("Engineering Scores", styles) + [table]


def _charts(score: EngineeringScore, severity_counts: Counter) -> list:
    # Reuse html_report's matplotlib renderers (base64 PNG) so the PDF charts
    # are identical to the HTML report's -- no second chart implementation.
    width = 3.3 * inch
    subscore_img = _image_from_base64(render_subscore_chart(score), width, width / _SUBSCORE_ASPECT)
    severity_b64 = render_severity_chart(severity_counts)
    severity_img = (
        _image_from_base64(severity_b64, width, width / _SEVERITY_ASPECT) if severity_b64 else Paragraph("", getSampleStyleSheet()["Normal"])
    )
    table = Table([[subscore_img, severity_img]], colWidths=[3.5 * inch, 3.5 * inch])
    table.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (0, 0), (-1, -1), "CENTER")]))
    return [Spacer(1, 10), table]


def _image_from_base64(b64: str, width: float, height: float) -> Image:
    return Image(io.BytesIO(base64.b64decode(b64)), width=width, height=height)


def _statistics(board: Board, styles: dict) -> list:
    via_count = sum(len(net.vias) for net in board.nets)
    trace_count = sum(len(net.traces) for net in board.nets)
    rows = [
        ("Board name", board.name),
        ("Dimensions", f"{board.width_mm:.1f}mm x {board.height_mm:.1f}mm"),
        ("Layer count", str(board.layer_count)),
        ("Components", str(len(board.components))),
        ("Nets", str(len(board.nets))),
        ("Trace segments", str(trace_count)),
        ("Vias", str(via_count)),
        ("Copper pours", str(len(board.pours))),
    ]
    data = [
        [Paragraph(f"<b>{escape(label)}</b>", styles["cell"]), Paragraph(escape(str(value)), styles["cell"])]
        for label, value in rows
    ]
    table = Table(data, colWidths=[2.5 * inch, 4.5 * inch])
    table.setStyle(
        TableStyle(
            [
                ("LINEBELOW", (0, 0), (-1, -1), 0.5, colors.HexColor("#eaeef2")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return _section_title("Board Statistics", styles) + [table]


def _issues(issues: list[Issue], styles: dict) -> list:
    title = _section_title("Warnings & Recommendations", styles)
    if not issues:
        return title + [Paragraph("No issues found by the deterministic check engine.", styles["muted"])]

    ordered = sorted(issues, key=lambda issue: SEVERITY_ORDER.index(issue.severity))
    header = [Paragraph(f"<b>{h}</b>", styles["cellHead"]) for h in ("ID", "Sev", "Category", "Finding", "Why it matters / fix")]
    data = [header]
    for issue in ordered:
        refs = f" ({escape(', '.join(issue.refs))})" if issue.refs else ""
        finding = f"<b>{escape(issue.summary)}</b>{refs}"
        detail = (
            f"{escape(issue.explanation)} <i>{escape(issue.principle)}</i>"
            f"<br/><b>Fix:</b> {escape(issue.suggested_fix)}"
        )
        # Severity reads as compact colored bold text (matching the HTML
        # report's badge color) rather than a heavy full-cell fill.
        severity = (
            f'<b><font color="{SEVERITY_COLORS[issue.severity]}">{escape(issue.severity.value)}</font></b>'
        )
        data.append(
            [
                Paragraph(escape(issue.id), styles["cell"]),
                Paragraph(severity, styles["cell"]),
                Paragraph(escape(issue.category.replace("_", " ").title()), styles["cell"]),
                Paragraph(finding, styles["cell"]),
                Paragraph(detail, styles["cell"]),
            ]
        )

    table = Table(data, colWidths=[0.7 * inch, 0.5 * inch, 0.9 * inch, 2.0 * inch, 2.9 * inch], repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#24292f")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#d0d7de")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    return title + [table]


def _ai_review(ai_review: str | None, styles: dict) -> list:
    title = _section_title("AI review", styles)
    if ai_review:
        return title + [Paragraph(text, styles["body"]) for text in _markdown_paragraphs(ai_review)]
    return title + [
        Paragraph(
            "No AI review was generated for this report. The findings above come entirely from the "
            "deterministic check engine.",
            styles["muted"],
        )
    ]


def _inline(text: str) -> str:
    """Escape, then turn **bold** and `code` into ReportLab markup."""
    text = escape(text, quote=False)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", text)
    return re.sub(r"`([^`]+)`", r'<font face="Courier">\1</font>', text)


def _markdown_paragraphs(source: str) -> list[str]:
    """The small Markdown subset the LLM explanation uses, as ReportLab paragraphs:
    headings become bold lines, list items get a bullet, blank lines split paragraphs."""
    out: list[str] = []
    buffer: list[str] = []

    def flush() -> None:
        if buffer:
            out.append(" ".join(buffer))
            buffer.clear()

    for raw in source.replace("\r\n", "\n").split("\n"):
        line = raw.strip()
        heading = re.match(r"^#{1,6}\s+(.*)$", line)
        item = re.match(r"^(?:[-*]|\d+[.)])\s+(.*)$", line)
        if not line:
            flush()
        elif heading:
            flush()
            out.append(f"<b>{_inline(heading.group(1))}</b>")
        elif item:
            flush()
            out.append(f"&bull; {_inline(item.group(1))}")
        else:
            buffer.append(_inline(line))
    flush()
    return out


def _known_limits(styles: dict) -> list:
    lines = "<br/>".join(f"&bull; {escape(line)}" for line in KNOWN_LIMITS)
    return [Spacer(1, 10), Paragraph(f"<b>Known limits</b><br/>{lines}", styles["muted"])]
