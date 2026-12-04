"""Builds the data files the project site reads, straight from the engine source.

    docs/engine/pcbinsight-engine.zip   the engine modules the in-browser checker runs
    docs/engine/examples/*.kicad_pcb     example boards the checker can load
    docs/data/checks.json                catalog of every check, read from the check modules
    docs/data/pipeline.json              each pipeline stage for one real board
    docs/data/site.json                  scoring constants and the known-limits wording

Run from backend/:  PYTHONPATH=. python scripts/build_site_data.py
tests/test_site_data.py fails when any of these is out of date.
"""

from __future__ import annotations

import ast
import importlib
import inspect
import io
import json
import sys
import zipfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
REPO = BACKEND.parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.analysis import _CATEGORY_PREFIX, _CHECK_MODULES, run_all_checks  # noqa: E402
from app.analysis.scoring import EVALUATED_SUBSCORES, deduction, score as compute_score, severity_points, subscore_for  # noqa: E402
from app.ai.summarizer import summarize  # noqa: E402
from app.parser.kicad_project import find_project_files, parse_board  # noqa: E402
from site_visuals import board_svg, severity_mix  # noqa: E402

DOCS = REPO / "docs"
ENGINE_ZIP = DOCS / "engine" / "pcbinsight-engine.zip"
EXAMPLES_OUT = DOCS / "engine" / "examples"
CHECKS_JSON = DOCS / "data" / "checks.json"
PIPELINE_JSON = DOCS / "data" / "pipeline.json"
SITE_JSON = DOCS / "data" / "site.json"
BOARD_IMAGES = DOCS / "images" / "boards"

# Category cards on the landing page: the corpus board that shows each one best.
CATEGORY_CARDS = [
    ("routing", "stm32_usb_dev", {"routing"}),
    ("power", "power_supply_board", {"power", "ground", "decoupling"}),
    ("signal", "rf_clock_board", {"signal_integrity", "differential_pairs"}),
    ("thermal", "thermal_reference", {"thermal", "placement"}),
    ("manufacturing", "manufacturing_reference", {"manufacturability"}),
]

# The two live AI validation runs of 4 Dec 2026 (reports/ai_validation.md holds
# the latest; run 1 is described in CHANGELOG.md). Recorded here for the chart.
AI_RUN_HISTORY = [
    {"run": "Run 1", "valid": 1, "repaired": 3, "withheld": 2, "incomplete_calls": 11, "invented_ids": 0, "cost_usd": 0.1742,
     "note": "review limit 800 tokens, chat 500"},
    {"run": "Run 2", "valid": 6, "repaired": 0, "withheld": 0, "incomplete_calls": 0, "invented_ids": 0, "cost_usd": 0.1180,
     "note": "limits raised to 2000 and 1000, prompts ask for a length"},
]

# Engine files the browser needs: parser, models, checks, scoring and the HTML
# report. Not the API server, the CLI, the PDF writer or the LLM client.
ENGINE_FILES = [
    "app/__init__.py",
    "app/models/__init__.py", "app/models/board.py", "app/models/issue.py",
    "app/parser/__init__.py", "app/parser/kicad_project.py", "app/parser/sexpr.py",
    "app/reports/__init__.py", "app/reports/coverage.py", "app/reports/theme.py",
    "app/reports/html_report.py", "app/reports/interactive_report.py",
] + sorted(f"app/analysis/{p.name}" for p in (BACKEND / "app" / "analysis").glob("*.py"))

SITE_EXAMPLES = sorted(p.name for p in (REPO / "examples").iterdir() if p.is_dir())
PIPELINE_BOARD = "stm32_usb_dev"
CATEGORY_LABELS = {
    "routing": "Routing", "power": "Power", "ground": "Ground", "differential_pairs": "Differential pairs",
    "decoupling": "Decoupling", "placement": "Placement", "manufacturability": "Manufacturability",
    "thermal": "Thermal", "signal_integrity": "Signal integrity",
}


# --- engine bundle -------------------------------------------------------------------


def engine_zip_bytes() -> bytes:
    """Deterministic zip (fixed timestamps, sorted entries), so a rebuild of
    unchanged sources gives identical bytes."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        for rel in sorted(ENGINE_FILES):
            info = zipfile.ZipInfo(rel, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            zf.writestr(info, (BACKEND / rel).read_bytes().replace(b"\r\n", b"\n"))
    return buffer.getvalue()


def example_files() -> dict[str, bytes]:
    out = {}
    for name in SITE_EXAMPLES:
        pcb = find_project_files(REPO / "examples" / name)["pcb"]
        out[f"{name}.kicad_pcb"] = pcb.read_bytes().replace(b"\r\n", b"\n")
    return out


# --- check catalog (read from the check modules' source) ---------------------------------


_PLACEHOLDERS = {
    "a.footprint.reference": "part A", "b.footprint.reference": "part B",
    "component.footprint.reference": "part", "ic.footprint.reference": "IC",
    "nearest.footprint.reference": "capacitor", "component.footprint.rotation": "angle",
    "component.kind": "part type", "ic.kind": "part type", "net.name": "net", "net_name": "net",
    "positive.name": "net+", "negative.name": "net-", "power_net": "power net", "names": "net names",
    "fraction * 100": "percent", "trace.width": "width", "total_length": "length", "edge_distance": "distance",
    "diff": "difference", "threshold": "limit", "count": "n", "len(ground_nets)": "n",
}


def _placeholder(field: ast.FormattedValue, module) -> str:
    """A readable stand-in for an f-string field: the real value for a module
    constant (a threshold), otherwise a short name in brackets."""
    source = ast.unparse(field.value)
    value = getattr(module, source, None)
    if source.isupper() and isinstance(value, (int, float)):
        return f"{value:g}"
    if source.startswith("len("):
        return "[n]"
    return f"[{_PLACEHOLDERS.get(source, source.split('.')[-1])}]"


def _text(node: ast.AST | None, module) -> str | None:
    """A string argument as written: literals kept, f-string fields shown as …"""
    if node is None:
        return None
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(v.value if isinstance(v, ast.Constant) else _placeholder(v, module) for v in node.values)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left, right = _text(node.left, module), _text(node.right, module)
        return (left or "") + (right or "")
    if isinstance(node, ast.Name) and isinstance(getattr(module, node.id, None), str):
        return getattr(module, node.id)
    return "…"


def _severities(node: ast.AST, func: ast.FunctionDef) -> list[str]:
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "Severity":
        return [node.attr.lower()]
    found = {n.attr.lower() for n in ast.walk(func)
             if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "Severity"}
    order = ["critical", "high", "medium", "low", "info"]
    return [s for s in order if s in found]


def _weights(node: ast.AST, func: ast.FunctionDef, module) -> list[float]:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return [float(node.value)]
    if isinstance(node, ast.Name):
        if isinstance(getattr(module, node.id, None), (int, float)) and node.id.isupper():
            return [float(getattr(module, node.id))]
        values = set()
        for n in ast.walk(func):
            if not isinstance(n, ast.Assign):
                continue
            for target in n.targets:
                if isinstance(target, ast.Name) and target.id == node.id:
                    values |= {float(c.value) for c in ast.walk(n.value)
                               if isinstance(c, ast.Constant) and isinstance(c.value, float)}
                elif isinstance(target, ast.Tuple) and isinstance(n.value, ast.Tuple):
                    for t, v in zip(target.elts, n.value.elts):
                        if isinstance(t, ast.Name) and t.id == node.id and isinstance(v, ast.Constant):
                            values.add(float(v.value))
        return sorted(values)
    return sorted({float(c.value) for c in ast.walk(node) if isinstance(c, ast.Constant) and isinstance(c.value, float)})


def _thresholds(funcs: list[ast.FunctionDef], module) -> dict:
    names = []
    for func in funcs:
        for n in ast.walk(func):
            if isinstance(n, ast.Name) and n.id.lstrip("_").isupper() and n.id not in names and "NDIGITS" not in n.id:
                value = getattr(module, n.id, None)
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    names.append(n.id)
                elif isinstance(value, dict) and all(isinstance(v, (int, float)) for v in value.values()):
                    names.append(n.id)
                elif isinstance(value, (tuple, list, set, frozenset)) and value and all(isinstance(v, str) for v in value):
                    names.append(n.id)
    out = {}
    for name in names:
        value = getattr(module, name)
        out[name.lstrip("_")] = sorted(value) if isinstance(value, (set, frozenset)) else value
    return out


def _helpers_called(func: ast.FunctionDef, defs: dict[str, ast.FunctionDef]) -> list[ast.FunctionDef]:
    called = {n.func.id for n in ast.walk(func) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    return [defs[name] for name in sorted(called) if name in defs and not name.startswith("_check")]


def check_catalog() -> list[dict]:
    rows = []
    for module in _CHECK_MODULES:
        tree = ast.parse(inspect.getsource(module))
        defs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        for func in defs.values():
            for call in ast.walk(func):
                if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "Issue"):
                    continue
                kw = {k.arg: k.value for k in call.keywords}
                category = kw["category"].value
                rows.append({
                    "category": category,
                    "category_label": CATEGORY_LABELS[category],
                    "id_prefix": _CATEGORY_PREFIX[category],
                    "area": subscore_for(category),
                    "module": module.__name__.rsplit(".", 1)[1],
                    "function": func.name,
                    "summary": _text(kw.get("summary"), module),
                    "explanation": _text(kw.get("explanation"), module),
                    "principle": _text(kw.get("principle"), module),
                    "suggested_fix": _text(kw.get("suggested_fix"), module),
                    "severities": _severities(kw["severity"], func),
                    "rule_weights": _weights(kw["confidence"], func, module),
                    "thresholds": _thresholds([func, *_helpers_called(func, defs)], module),
                })
    return rows


# --- pipeline walkthrough for one real board -----------------------------------------------


def _excerpt(text: str, needles: list[str], context: int = 0) -> list[str]:
    lines = text.splitlines()
    picked: list[str] = []
    for needle in needles:
        for i, line in enumerate(lines):
            if needle in line:
                block = lines[i: i + 1 + context]
                picked.extend(["…"] + [b.rstrip() for b in block])
                break
    return picked


def pipeline() -> dict:
    board_dir = REPO / "examples" / PIPELINE_BOARD
    pcb = find_project_files(board_dir)["pcb"]
    raw = pcb.read_text(encoding="utf-8")
    board = parse_board(pcb, board_dir)
    issues = run_all_checks(board)
    score = compute_score(issues)
    digest = summarize(board, issues, score)
    validation = json.loads((REPO / "reports" / "ai_validation.json").read_text(encoding="utf-8"))
    captured = next(b for b in validation["boards"] if b["board_name"] == PIPELINE_BOARD)

    first_net = next(n for n in board.nets if n.traces)
    deductions = [
        {"id": i.id, "area": subscore_for(i.category), "severity": i.severity.value,
         "points": severity_points(i.severity), "weight": i.confidence, "deducted": round(deduction(i), 2)}
        for i in issues
    ]
    return {
        "board": PIPELINE_BOARD,
        "file": {
            "name": pcb.name,
            "bytes": len(raw.encode("utf-8")),
            "lines": raw.count("\n") + 1,
            "head": [line.rstrip() for line in raw.splitlines()[:6]],
            "excerpts": _excerpt(raw, ['(footprint "', "(segment", "(via", "(zone"], context=0),
        },
        "model": {
            "name": board.name, "layers": board.layer_count, "width_mm": board.width_mm, "height_mm": board.height_mm,
            "components": len(board.components), "nets": len(board.nets),
            "traces": sum(len(n.traces) for n in board.nets), "vias": sum(len(n.vias) for n in board.nets),
            "pours": len(board.pours), "limitations": board.limitations,
            "sample_net": json.loads(first_net.model_dump_json())
            | {"traces": [json.loads(t.model_dump_json()) for t in first_net.traces[:2]]},
        },
        "findings": [
            {"id": i.id, "category": i.category, "severity": i.severity.value, "weight": i.confidence,
             "summary": i.summary, "has_location": i.location is not None}
            for i in issues
        ],
        "score": {
            "overall": score.overall, "formula_version": score.formula_version,
            "areas": [{"name": s.category, "score": s.score} for s in score.subscores],
            "evaluated": list(EVALUATED_SUBSCORES), "deductions": deductions,
        },
        "digest": {
            "keys": sorted(digest.keys()),
            "issue_example": digest["issues"][0] if digest.get("issues") else None,
            "has_geometry": any(k in json.dumps(digest) for k in ('"traces"', '"start"', '"position"')),
        },
        "ai": {
            "status": captured["review"]["status"],
            "attempts": captured["review"]["attempts"],
            "unknown_ids": captured["review"].get("first_attempt_unknown_ids", []),
            "text": captured["review"]["text"],
            "run": validation["generated_at"][:10],
        },
    }


def _corpus() -> list[tuple[str, object, list]]:
    out = []
    for d in sorted(p for p in (REPO / "examples").iterdir() if p.is_dir()):
        board = parse_board(find_project_files(d)["pcb"], d)
        out.append((d.name, board, run_all_checks(board)))
    return out


def corpus_summary(corpus) -> list[dict]:
    rows = []
    for name, board, issues in corpus:
        cats: dict[str, int] = {}
        for i in issues:
            cats[i.category] = cats.get(i.category, 0) + 1
        rows.append({
            "board": name, "score": compute_score(issues).overall, "findings": len(issues),
            "severity": severity_mix(issues), "categories": cats, "layers": board.layer_count,
            "components": len(board.components), "on_site": name in SITE_EXAMPLES,
        })
    return rows


def board_images(corpus) -> dict[Path, bytes]:
    by_name = {name: (board, issues) for name, board, issues in corpus}
    files = {BOARD_IMAGES / f"{name}.svg": board_svg(board, issues).encode("utf-8") for name, board, issues in corpus}
    for key, name, cats in CATEGORY_CARDS:
        board, issues = by_name[name]
        files[BOARD_IMAGES / f"card-{key}.svg"] = board_svg(board, issues, highlight=cats).encode("utf-8")
    return files


def site_facts() -> dict:
    from app.models.issue import Severity
    from app.reports.coverage import KNOWN_LIMITS, NA_SENTENCE
    from app.reports.html_report import _CONFIDENCE_FLOOR

    return {
        "severity_points": {sev.value: severity_points(sev) for sev in Severity},
        "evaluated_areas": list(EVALUATED_SUBSCORES),
        "category_area": {cat: subscore_for(cat) for cat in CATEGORY_LABELS},
        "category_labels": CATEGORY_LABELS,
        "known_limits": list(KNOWN_LIMITS),
        "na_sentence": NA_SENTENCE,
        "low_weight_line": _CONFIDENCE_FLOOR,
        "corpus": corpus_summary(_corpus()),
        "ai_runs": AI_RUN_HISTORY,
        "category_cards": [{"key": k, "board": b, "categories": sorted(c)} for k, b, c in CATEGORY_CARDS],
    }


def _json(data) -> str:
    return json.dumps(data, indent=1, ensure_ascii=False) + "\n"


def outputs() -> dict[Path, bytes]:
    files = {
        ENGINE_ZIP: engine_zip_bytes(),
        CHECKS_JSON: _json(check_catalog()).encode("utf-8"),
        PIPELINE_JSON: _json(pipeline()).encode("utf-8"),
        SITE_JSON: _json(site_facts()).encode("utf-8"),
    }
    for name, data in example_files().items():
        files[EXAMPLES_OUT / name] = data
    files.update(board_images(_corpus()))
    return files


def main() -> None:
    for path, data in outputs().items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        print(f"wrote {path.relative_to(REPO)} ({len(data):,} bytes)")


if __name__ == "__main__":
    importlib.invalidate_caches()
    main()
