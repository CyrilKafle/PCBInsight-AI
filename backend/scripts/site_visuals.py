"""Standalone SVG pictures of real boards for the project site.

Each picture is drawn from a parsed .kicad_pcb: the outline, copper pours,
traces by layer, vias, parts (rotated as placed) and the engine's findings as
markers coloured by severity. Nothing is invented; a board with no located
findings simply has no markers. Used by build_site_data.py."""

from __future__ import annotations

from html import escape

from app.models.board import Board
from app.models.issue import Issue

SEVERITY_COLOR = {
    "critical": "#ff5d5d", "high": "#ff7b72", "medium": "#f0883e", "low": "#e3b341", "info": "#8b96a5",
}
LAYER_COLOR = {"F.Cu": "#d9b35f", "B.Cu": "#6f9fd8", "In1.Cu": "#c7835a", "In2.Cu": "#8fb37a"}


def _component(c, label_size: float) -> str:
    x, y = c.footprint.position.x, c.footprint.position.y
    kind = c.kind
    w, h = (6.0, 6.0) if kind in ("MCU", "FPGA", "IC") else (4.0, 3.0) if kind in ("regulator", "connector") else (2.0, 1.2)
    rot = c.footprint.rotation or 0
    pad = min(w, h) * 0.35
    body = "#202a26" if kind in ("MCU", "FPGA", "IC", "regulator") else "#2b2f2d"
    pads = (
        f'<rect x="{-w / 2 - pad * 0.2:.2f}" y="{-h / 2 + h * 0.15:.2f}" width="{pad:.2f}" height="{h * 0.7:.2f}" fill="#cfd3d0"/>'
        f'<rect x="{w / 2 - pad * 0.8:.2f}" y="{-h / 2 + h * 0.15:.2f}" width="{pad:.2f}" height="{h * 0.7:.2f}" fill="#cfd3d0"/>'
    )
    if kind in ("MCU", "FPGA", "IC"):
        pins = "".join(
            f'<rect x="{-w / 2 + 0.6 + k * (w - 1.2) / 7:.2f}" y="{-h / 2 - 0.5:.2f}" width="0.35" height="0.6" fill="#cfd3d0"/>'
            f'<rect x="{-w / 2 + 0.6 + k * (w - 1.2) / 7:.2f}" y="{h / 2 - 0.1:.2f}" width="0.35" height="0.6" fill="#cfd3d0"/>'
            for k in range(8)
        )
        pads = pins + f'<circle cx="{-w / 2 + 0.9:.2f}" cy="{-h / 2 + 0.9:.2f}" r="0.35" fill="#59625e"/>'
    label = escape(c.footprint.reference)
    return (
        f'<g transform="translate({x:.2f},{y:.2f}) rotate({rot:g})">'
        f'<rect x="{-w / 2:.2f}" y="{-h / 2:.2f}" width="{w:.2f}" height="{h:.2f}" rx="0.3" fill="{body}"/>{pads}</g>'
        f'<text x="{x:.2f}" y="{y - h / 2 - label_size * 0.7:.2f}" font-size="{label_size:.2f}" fill="#e8ece9" fill-opacity=".75" text-anchor="middle" '
        f'font-family="Segoe UI,Arial,sans-serif">{label}</text>'
    )


def board_svg(board: Board, issues: list[Issue], highlight: set[str] | None = None, title: str | None = None) -> str:
    """highlight: categories whose findings are drawn; None draws all of them."""
    ox, oy, w, h = board.origin.x, board.origin.y, board.width_mm, board.height_mm
    pad = max(w, h) * 0.06
    vb = f"{ox - pad:.2f} {oy - pad:.2f} {w + 2 * pad:.2f} {h + 2 * pad:.2f}"
    pours = "".join(
        '<polygon points="{}" fill="#1f6a44" fill-opacity=".55"/>'.format(" ".join(f"{p.x:.2f},{p.y:.2f}" for p in pour.outline))
        for pour in board.pours if len(pour.outline) >= 3
    )
    layers = sorted({t.layer for n in board.nets for t in n.traces}, key=lambda l: (l != "B.Cu", l))
    traces = "".join(
        f'<line x1="{t.start.x:.2f}" y1="{t.start.y:.2f}" x2="{t.end.x:.2f}" y2="{t.end.y:.2f}" '
        f'stroke="{LAYER_COLOR.get(t.layer, "#b9a37a")}" stroke-width="{max(t.width, 0.18):.2f}" stroke-linecap="round"/>'
        for layer in layers for n in board.nets for t in n.traces if t.layer == layer
    )
    vias = "".join(
        f'<circle cx="{v.position.x:.2f}" cy="{v.position.y:.2f}" r="{max(v.diameter / 2, 0.3):.2f}" fill="#d9b35f"/>'
        f'<circle cx="{v.position.x:.2f}" cy="{v.position.y:.2f}" r="{max(v.drill / 2, 0.12):.2f}" fill="#0b2417"/>'
        for n in board.nets for v in n.vias
    )
    label_size = min(1.3, max(0.55, max(w, h) * 0.028))
    comps = "".join(_component(c, label_size) for c in board.components)
    r = max(w, h) * 0.022
    markers = "".join(
        f'<g class="mk"><circle cx="{i.location.x:.2f}" cy="{i.location.y:.2f}" r="{r * 1.9:.2f}" fill="{SEVERITY_COLOR[i.severity.value]}" fill-opacity=".22">'
        f'<animate attributeName="r" values="{r * 1.3:.2f};{r * 2.4:.2f};{r * 1.3:.2f}" dur="2.4s" repeatCount="indefinite"/></circle>'
        f'<circle cx="{i.location.x:.2f}" cy="{i.location.y:.2f}" r="{r:.2f}" fill="{SEVERITY_COLOR[i.severity.value]}" stroke="#0b0b0b" stroke-width="{r * 0.25:.2f}"/></g>'
        for i in issues
        if i.location is not None and (highlight is None or i.category in highlight)
    )
    grid = max(w, h) / 12
    label = escape(title or board.name)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{vb}" role="img" aria-label="{label}">'
        f"<title>{label}</title>"
        f'<defs><pattern id="g" width="{grid:.2f}" height="{grid:.2f}" patternUnits="userSpaceOnUse">'
        f'<path d="M {grid:.2f} 0 L 0 0 0 {grid:.2f}" fill="none" stroke="#ffffff" stroke-opacity=".035" stroke-width="{grid * 0.02:.3f}"/></pattern></defs>'
        f'<rect x="{ox - pad:.2f}" y="{oy - pad:.2f}" width="{w + 2 * pad:.2f}" height="{h + 2 * pad:.2f}" fill="#0d0f0e"/>'
        f'<rect x="{ox - pad:.2f}" y="{oy - pad:.2f}" width="{w + 2 * pad:.2f}" height="{h + 2 * pad:.2f}" fill="url(#g)"/>'
        f'<rect x="{ox:.2f}" y="{oy:.2f}" width="{w:.2f}" height="{h:.2f}" rx="{min(w, h) * 0.03:.2f}" fill="#0f3d27" stroke="#d6c58a" stroke-width="{max(w, h) * 0.004:.3f}"/>'
        f"{pours}{traces}{vias}{comps}{markers}</svg>"
    )


def severity_mix(issues: list[Issue]) -> dict[str, int]:
    out: dict[str, int] = {}
    for i in issues:
        out[i.severity.value] = out.get(i.severity.value, 0) + 1
    return out

