"""The project site's generated files match the engine.

docs/engine/ and docs/data/ are built by scripts/build_site_data.py. If a check,
a threshold, the report code or the example boards change, these tests fail
until the files are rebuilt, so the site never describes an older engine."""

import importlib.util
import io
import json
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("build_site_data", BACKEND / "scripts" / "build_site_data.py")
site = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(site)


@pytest.fixture(scope="module")
def built():
    return site.outputs()


def _same(path: Path, data: bytes) -> bool:
    if not path.exists():
        return False
    on_disk = path.read_bytes()
    if path.suffix == ".zip":
        # Compare the files inside: compressed bytes differ between zlib builds.
        def contents(blob: bytes) -> dict[str, bytes]:
            with zipfile.ZipFile(io.BytesIO(blob)) as zf:
                return {name: zf.read(name) for name in zf.namelist()}

        return contents(on_disk) == contents(data)
    # Text files may be checked out with CRLF line endings on Windows.
    crlf, lf = bytes([13, 10]), bytes([10])
    return on_disk.replace(crlf, lf) == data.replace(crlf, lf)


def test_generated_site_files_are_current(built):
    stale = [str(path.relative_to(site.REPO)) for path, data in built.items() if not _same(path, data)]
    assert not stale, f"Rebuild with `PYTHONPATH=. python scripts/build_site_data.py`: {stale}"


def test_catalog_covers_every_check_category_and_site_claim(built):
    catalog = json.loads(built[site.CHECKS_JSON])
    assert {row["category"] for row in catalog} == set(site._CATEGORY_PREFIX)
    functions = {(row["module"], row["function"]) for row in catalog}
    assert len(functions) == 28  # "28 checks" on the site and in the README
    for row in catalog:
        assert row["severities"], row["function"]
        assert row["rule_weights"] and all(0 < w <= 1 for w in row["rule_weights"]), row["function"]
        assert row["summary"] and row["principle"] and row["suggested_fix"], row["function"]


def test_pipeline_digest_has_no_board_geometry(built):
    data = json.loads(built[site.PIPELINE_JSON])
    assert data["digest"]["has_geometry"] is False
    assert data["score"]["overall"] == 97 and len(data["findings"]) == 8


def test_bundled_engine_runs_without_server_pdf_or_ai_packages(tmp_path, built):
    """The browser bundle alone (no matplotlib, FastAPI, ReportLab or the LLM
    client) parses, checks, scores and renders a board, with the same score."""
    zipfile.ZipFile(io.BytesIO(built[site.ENGINE_ZIP])).extractall(tmp_path / "engine")
    board = site.REPO / "examples" / "flawed_reference"
    script = f"""
import sys
for blocked in ("matplotlib", "fastapi", "reportlab", "anthropic"):
    sys.modules[blocked] = None
sys.path.insert(0, {str(tmp_path / "engine")!r})
from pathlib import Path
from app.parser.kicad_project import find_project_files, parse_board
from app.analysis import run_all_checks
from app.analysis.scoring import score
from app.reports.interactive_report import render
d = Path({str(board)!r})
b = parse_board(find_project_files(d)["pcb"], d)
i = run_all_checks(b)
s = score(i)
html = render(b, i, s, None, brand_label="report")
print(s.overall, len(i), "PCBInsight<span class=\\"brand-slash\\"> / </span>report" in html)
"""
    out = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, cwd=tmp_path)
    assert out.returncode == 0, out.stderr
    assert out.stdout.split() == ["81", "24", "True"]
