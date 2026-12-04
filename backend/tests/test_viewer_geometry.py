"""Viewer accuracy check against known geometry (P2).

A hand-written board with coordinates chosen in advance: the Edge.Cuts outline
starts at (100, 50), not at the origin, one part is rotated 90 degrees and one
37 degrees, and there is one trace, one via and one pour. The test checks that

* the board map in the HTML report draws every item exactly where the file
  puts it, shifted by the outline corner and nothing else, and
* the JSON the dashboard draws from carries the same raw coordinates.

The expected numbers below are written out by hand, not computed by the code
under test."""

import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models.board import Point
from app.models.issue import Issue, Severity
from app.parser.kicad_project import TESTED_FORMAT_VERSIONS, parse_board
from app.reports import interactive_report as ir

_VERSION = next(iter(TESTED_FORMAT_VERSIONS))

KNOWN_BOARD = f"""(kicad_pcb (version {_VERSION}) (generator "pcbnew")
  (layers (0 "F.Cu" signal) (31 "B.Cu" signal) (44 "Edge.Cuts" user))
  (net 0 "") (net 1 "GND") (net 2 "VCC")
  (gr_rect (start 100 50) (end 150 90) (layer "Edge.Cuts"))
  (footprint "Conn:USB_C" (layer "F.Cu") (at 101 70 90)
    (property "Reference" "J1") (property "Value" "USB_C") (pad "1" smd (at 0 0) (net 1 "GND")))
  (footprint "R:R_0603" (layer "F.Cu") (at 120 60 37)
    (property "Reference" "R1") (property "Value" "10k") (pad "1" smd (at 0 0) (net 2 "VCC")))
  (segment (start 110 60) (end 140 60) (width 0.25) (layer "F.Cu") (net 2))
  (via (at 130 80) (size 0.8) (drill 0.4) (layers "F.Cu" "B.Cu") (net 1))
  (zone (net 1) (net_name "GND") (layer "B.Cu")
    (polygon (pts (xy 102 52) (xy 148 52) (xy 148 88) (xy 102 88))))
)"""

# Expected positions on the map = file coordinates minus the outline corner (100, 50).
EXPECTED_TRACE = (10.0, 10.0, 40.0, 10.0)
EXPECTED_VIA = (30.0, 30.0)
EXPECTED_PARTS = {"J1": (1.0, 20.0), "R1": (20.0, 10.0)}
EXPECTED_POUR = [(2.0, 2.0), (48.0, 2.0), (48.0, 38.0), (2.0, 38.0)]
WIDTH, HEIGHT = 50.0, 40.0


@pytest.fixture
def board_dir(tmp_path: Path) -> Path:
    (tmp_path / "known.kicad_pcb").write_text(KNOWN_BOARD, encoding="utf-8")
    return tmp_path


@pytest.fixture
def board(board_dir: Path):
    return parse_board(board_dir / "known.kicad_pcb")


def _issue_at(x: float, y: float) -> Issue:
    return Issue(
        id="RTE-001",
        category="routing",
        severity=Severity.LOW,
        confidence=0.4,
        summary="Marker placement probe",
        explanation="Test finding pinned to a known point.",
        principle="n/a",
        suggested_fix="n/a",
        location=Point(x=x, y=y),
    )


def _svg(board, issues) -> ET.Element:
    html = ir._board_svg(board, issues)
    svg = re.search(r"<svg id=\"board-svg\".*?</svg>", html, re.S).group(0)
    return ET.fromstring(svg)


def _f(el: ET.Element, name: str) -> float:
    return float(el.get(name))


def test_parser_reads_the_known_coordinates(board):
    assert (board.origin.x, board.origin.y, board.width_mm, board.height_mm) == (100, 50, 50, 40)
    trace = next(t for n in board.nets for t in n.traces)
    assert (trace.start.x, trace.start.y, trace.end.x, trace.end.y) == (110, 60, 140, 60)
    via = next(v for n in board.nets for v in n.vias)
    assert (via.position.x, via.position.y) == (130, 80)


def test_map_outline_matches_board_size(board):
    svg = _svg(board, [])
    outline = svg.find(".//{*}rect[@class='outline']")
    assert (_f(outline, "x"), _f(outline, "y")) == (0.0, 0.0)
    assert (_f(outline, "width"), _f(outline, "height")) == (WIDTH, HEIGHT)


def test_map_draws_trace_via_parts_and_pour_at_known_positions(board):
    svg = _svg(board, [])
    line = svg.find(".//{*}line")
    assert tuple(_f(line, k) for k in ("x1", "y1", "x2", "y2")) == EXPECTED_TRACE

    via = svg.find(".//{*}circle[@class='via']")
    assert (_f(via, "cx"), _f(via, "cy")) == EXPECTED_VIA

    parts = {}
    for group in svg.iter():
        if "comp" in (group.get("class") or "").split():
            ref = group.find("{*}text").text
            x, y = map(float, re.match(r"translate\(([-\d.]+),([-\d.]+)\)", group.get("transform")).groups())
            parts[ref] = (x, y)
    assert parts == EXPECTED_PARTS

    polygon = svg.find(".//{*}polygon")
    points = [tuple(map(float, p.split(","))) for p in polygon.get("points").split()]
    assert points == EXPECTED_POUR


def test_every_drawn_point_lies_inside_the_outline(board):
    svg = _svg(board, [])
    coords: list[tuple[float, float]] = []
    for el in svg.iter():
        if el.tag.endswith("line"):
            coords += [(_f(el, "x1"), _f(el, "y1")), (_f(el, "x2"), _f(el, "y2"))]
        elif el.tag.endswith("circle"):
            coords.append((_f(el, "cx"), _f(el, "cy")))
    assert coords
    for x, y in coords:
        assert 0 <= x <= WIDTH and 0 <= y <= HEIGHT, (x, y)


def test_finding_marker_sits_on_its_board_location(board):
    svg = _svg(board, [_issue_at(130, 80)])  # same point as the via
    marker = svg.find(".//{*}circle[@class='marker']")
    assert (_f(marker, "cx"), _f(marker, "cy")) == EXPECTED_VIA


def test_dashboard_payload_keeps_raw_file_coordinates(board_dir: Path):
    """The React board view draws in file coordinates and frames the outline at
    board.origin, so the API must pass the coordinates through unchanged."""
    client = TestClient(app)
    files = [("files", ("known.kicad_pcb", (board_dir / "known.kicad_pcb").read_bytes(), "application/octet-stream"))]
    response = client.post("/api/review", files=files)
    assert response.status_code == 200
    data = response.json()["board"]
    assert (data["origin"]["x"], data["origin"]["y"], data["width_mm"], data["height_mm"]) == (100, 50, 50, 40)
    trace = next(t for n in data["nets"] for t in n["traces"])
    assert (trace["start"]["x"], trace["start"]["y"], trace["end"]["x"], trace["end"]["y"]) == (110, 60, 140, 60)
    parts = {c["footprint"]["reference"]: c["footprint"] for c in data["components"]}
    assert (parts["J1"]["position"]["x"], parts["J1"]["position"]["y"], parts["J1"]["rotation"]) == (101, 70, 90)
    assert (parts["R1"]["position"]["x"], parts["R1"]["position"]["y"], parts["R1"]["rotation"]) == (120, 60, 37)
