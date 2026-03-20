"""
Dashboard generator — single HTML page with navigation across all trend tests.

Discovers every report folder (containing run_*.json files) under
tests/trend/reports/ and renders them as selectable panels with a
breadcrumb-style sidebar navigation.

Usage:
    python -m tests.trend.engine.reports.dashboard          # writes dashboard.html
    python -m tests.trend.engine.reports.dashboard --open   # writes and opens in browser
"""

from __future__ import annotations

import json
import statistics
import webbrowser
from pathlib import Path

from trendsetter.engine.reports.html_report import (
    _build_report_content,
    _esc,
    _load_all_runs,
    _score_hex,
)

# Anchor: trendsetter/trends/ directory
_TREND_ROOT = Path(__file__).resolve().parent.parent.parent / "trends"
_REPORTS_ROOT = _TREND_ROOT / "reports"


# ── Discovery ────────────────────────────────────────────────────────

def _discover_tests(reports_root: Path) -> list[dict]:
    """Find all folders that contain run_*.json files.

    Returns a sorted list of dicts:
        { "path": Path, "rel": "a/b/c", "test_id": str, "runs": [...] }
    """
    tests: list[dict] = []
    if not reports_root.is_dir():
        return tests

    for run_file in sorted(reports_root.rglob("run_*.json")):
        folder = run_file.parent
        # Skip if we already registered this folder
        if any(t["path"] == folder for t in tests):
            continue

        runs = _load_all_runs(folder)
        if not runs:
            continue

        rel = folder.relative_to(reports_root)
        test_id = runs[0].get("test_id", str(rel))

        tests.append({
            "path": folder,
            "rel": str(rel).replace("\\", "/"),
            "test_id": test_id,
            "runs": runs,
        })

    tests.sort(key=lambda t: t["rel"])
    return tests


# ── Nav tree builder ─────────────────────────────────────────────────

def _build_nav_tree(tests: list[dict]) -> list[dict]:
    """Build a nested tree structure from folder paths for breadcrumb nav.

    Each node: { "name": str, "children": [...], "test_idx": int | None }
    """
    root: list[dict] = []

    for idx, test in enumerate(tests):
        parts = test["rel"].split("/")
        current = root
        for depth, part in enumerate(parts):
            existing = next((n for n in current if n["name"] == part), None)
            if existing is None:
                existing = {"name": part, "children": [], "test_idx": None}
                current.append(existing)
            if depth == len(parts) - 1:
                existing["test_idx"] = idx
            current = existing["children"]

    return root


def _render_nav_items(nodes: list[dict], tests: list[dict], depth: int = 0) -> str:
    """Render the nav tree as nested HTML list items."""
    html_parts = []
    for node in nodes:
        has_children = bool(node["children"])
        is_leaf = node["test_idx"] is not None

        if is_leaf:
            idx = node["test_idx"]
            test = tests[idx]
            runs = test["runs"]
            # Compute latest overall score for badge
            latest_run = runs[-1]
            all_scores = [
                fs["score"]
                for item in latest_run["item_results"]
                for fs in item["field_scores"]
            ]
            overall = statistics.mean(all_scores) if all_scores else 0.0
            badge_color = _score_hex(overall)
            n_runs = len(runs)

            html_parts.append(
                f'<li class="nav-leaf" data-panel="{idx}">'
                f'<span class="nav-link" onclick="showPanel({idx})">'
                f'<span class="nav-name">{_esc(node["name"])}</span>'
                f'<span class="nav-badge" style="background:{badge_color}20;color:{badge_color}">'
                f'{overall:.0%}</span>'
                f'<span class="nav-runs">{n_runs} run{"s" if n_runs != 1 else ""}</span>'
                f'</span>'
            )
            if has_children:
                html_parts.append(
                    f'<ul>{ _render_nav_items(node["children"], tests, depth + 1) }</ul>')
            html_parts.append('</li>')
        else:
            html_parts.append(
                f'<li class="nav-folder">'
                f'<span class="nav-folder-name">{_esc(node["name"])}</span>'
                f'<ul>{ _render_nav_items(node["children"], tests, depth + 1) }</ul>'
                f'</li>'
            )

    return "".join(html_parts)


# ── Dashboard HTML ───────────────────────────────────────────────────

def generate_dashboard(reports_root: Path | None = None) -> str:
    """Generate dashboard.html in the reports root. Returns the output path."""
    root = Path(reports_root) if reports_root else _REPORTS_ROOT
    tests = _discover_tests(root)
    if not tests:
        print("[dashboard] No test results found under", root)
        return ""

    # Build nav
    tree = _build_nav_tree(tests)
    nav_html = _render_nav_items(tree, tests)

    # Build report panels (each with unique prefix)
    panels = []
    for idx, test in enumerate(tests):
        prefix = f"t{idx}_"
        content = _build_report_content(
            test["test_id"], test["runs"], prefix=prefix)
        display = "block" if idx == 0 else "none"
        panels.append(
            f'<div class="report-panel" id="panel{idx}" style="display:{display}">'
            f'{content}</div>'
        )

    html = _dashboard_template(
        nav_html=nav_html,
        panels_html="\n".join(panels),
        n_tests=len(tests),
    )

    out_path = root / "dashboard.html"
    out_path.write_text(html, encoding="utf-8")
    print(f"[dashboard] {len(tests)} tests → {out_path}")
    return str(out_path)


def _dashboard_template(nav_html: str, panels_html: str, n_tests: int) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Trend Dashboard</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4"></script>
<style>
  :root {{
    --bg: #0d1117; --card: #161b22; --border: #30363d;
    --text: #e6edf3; --dim: #8b949e; --green: #3fb950;
    --yellow: #d29922; --red: #f85149; --blue: #58a6ff;
    --purple: #bc8cff; --sidebar-w: 300px;
  }}
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ background: var(--bg); color: var(--text); font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif; }}

  /* Layout */
  .dashboard {{ display: flex; min-height: 100vh; }}
  .sidebar {{ width: var(--sidebar-w); min-width: var(--sidebar-w); background: var(--card); border-right: 1px solid var(--border); padding: 20px 0; overflow-y: auto; position: sticky; top: 0; height: 100vh; }}
  .main {{ flex: 1; padding: 24px; min-width: 0; overflow-x: hidden; }}

  /* Sidebar */
  .sidebar-header {{ padding: 0 16px 16px; border-bottom: 1px solid var(--border); margin-bottom: 12px; }}
  .sidebar-title {{ font-size: 1.1rem; font-weight: 700; color: var(--text); }}
  .sidebar-meta {{ font-size: 0.75rem; color: var(--dim); margin-top: 4px; }}

  .sidebar ul {{ list-style: none; }}
  .sidebar li {{ margin: 0; }}

  .nav-folder-name {{
    display: block; padding: 6px 16px; font-size: 0.75rem; font-weight: 600;
    color: var(--dim); text-transform: uppercase; letter-spacing: 0.05em;
    margin-top: 12px;
  }}
  .nav-link {{
    display: flex; align-items: center; gap: 8px;
    padding: 8px 16px 8px 24px; cursor: pointer; border-left: 3px solid transparent;
    transition: background 0.15s, border-color 0.15s;
  }}
  .nav-link:hover {{ background: rgba(88,166,255,0.08); }}
  .nav-leaf.active > .nav-link {{ background: rgba(88,166,255,0.12); border-left-color: var(--blue); }}
  .nav-name {{ flex: 1; font-size: 0.85rem; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}
  .nav-badge {{ font-size: 0.7rem; padding: 2px 6px; border-radius: 8px; font-weight: 600; font-family: 'SFMono-Regular', Consolas, monospace; white-space: nowrap; }}
  .nav-runs {{ font-size: 0.7rem; color: var(--dim); white-space: nowrap; }}

  /* Nested nav indentation */
  .sidebar ul ul .nav-folder-name {{ padding-left: 28px; }}
  .sidebar ul ul .nav-link {{ padding-left: 36px; }}
  .sidebar ul ul ul .nav-folder-name {{ padding-left: 40px; }}
  .sidebar ul ul ul .nav-link {{ padding-left: 48px; }}
  .sidebar ul ul ul ul .nav-folder-name {{ padding-left: 52px; }}
  .sidebar ul ul ul ul .nav-link {{ padding-left: 60px; }}
  .sidebar ul ul ul ul ul .nav-folder-name {{ padding-left: 64px; }}
  .sidebar ul ul ul ul ul .nav-link {{ padding-left: 72px; }}
  .sidebar ul ul ul ul ul ul .nav-folder-name {{ padding-left: 76px; }}
  .sidebar ul ul ul ul ul ul .nav-link {{ padding-left: 84px; }}

  /* Report content (reuse existing styles) */
  .container {{ max-width: 100%; }}
  h1 {{ font-size: 1.8rem; margin-bottom: 8px; }}
  h2 {{ font-size: 1.3rem; margin: 32px 0 16px; color: var(--blue); border-bottom: 1px solid var(--border); padding-bottom: 8px; }}
  .meta {{ color: var(--dim); font-size: 0.9rem; margin-bottom: 24px; }}
  .score-badge {{ display: inline-block; padding: 4px 12px; border-radius: 12px; font-weight: 600; font-size: 1.1rem; }}
  .score-green {{ background: rgba(63,185,80,0.15); color: var(--green); }}
  .score-yellow {{ background: rgba(210,153,34,0.15); color: var(--yellow); }}
  .score-red {{ background: rgba(248,81,73,0.15); color: var(--red); }}
  .card {{ background: var(--card); border: 1px solid var(--border); border-radius: 8px; padding: 20px; margin-bottom: 20px; }}
  .chart-container {{ position: relative; height: 300px; }}
  .chart-container-sm {{ position: relative; height: 200px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.85rem; }}
  th, td {{ padding: 8px 12px; text-align: left; border-bottom: 1px solid var(--border); }}
  th {{ color: var(--dim); font-weight: 600; }}
  .score-cell {{ font-weight: 600; font-family: 'SFMono-Regular', Consolas, monospace; }}
  .flex-row {{ display: flex; gap: 20px; margin-bottom: 4px; }}
  .flex-row > .flex-col {{ flex: 1; min-width: 0; }}
  .stable {{ color: var(--green); }}
  .unstable {{ color: var(--red); }}
  .diff-exp {{ color: var(--green); font-size: 0.8rem; }}
  .diff-act {{ color: var(--red); font-size: 0.8rem; }}
  select {{ background: var(--card); color: var(--text); border: 1px solid var(--border); border-radius: 6px; padding: 6px 12px; font-size: 0.9rem; cursor: pointer; }}
  select:focus {{ outline: 1px solid var(--blue); }}

  @media (max-width: 900px) {{
    .dashboard {{ flex-direction: column; }}
    .sidebar {{ width: 100%; height: auto; position: relative; border-right: none; border-bottom: 1px solid var(--border); }}
    .flex-row {{ flex-direction: column; }}
  }}
</style>
</head>
<body>
<div class="dashboard">
  <nav class="sidebar">
    <div class="sidebar-header">
      <div class="sidebar-title">Trend Dashboard</div>
      <div class="sidebar-meta">{n_tests} test{"s" if n_tests != 1 else ""}</div>
    </div>
    <ul>{nav_html}</ul>
  </nav>
  <div class="main">
    {panels_html}
  </div>
</div>
<script>
function showPanel(idx) {{
  // Hide all panels
  document.querySelectorAll('.report-panel').forEach(p => p.style.display = 'none');
  // Show selected
  const panel = document.getElementById('panel' + idx);
  if (panel) panel.style.display = 'block';
  // Update active nav
  document.querySelectorAll('.nav-leaf').forEach(li => li.classList.remove('active'));
  const leaf = document.querySelector('.nav-leaf[data-panel="' + idx + '"]');
  if (leaf) leaf.classList.add('active');
}}
// Mark first item as active on load
document.addEventListener('DOMContentLoaded', () => {{
  const first = document.querySelector('.nav-leaf');
  if (first) first.classList.add('active');
}});
</script>
</body>
</html>"""


# ── CLI entry point ──────────────────────────────────────────────────

def main():
    import argparse
    parser = argparse.ArgumentParser(
        description="Generate trend test dashboard")
    parser.add_argument("--open", action="store_true",
                        help="Open in browser after generating")
    parser.add_argument("--reports-dir", type=str, default=None,
                        help="Custom reports root directory")
    args = parser.parse_args()

    root = Path(args.reports_dir) if args.reports_dir else None
    path = generate_dashboard(root)
    if path and args.open:
        webbrowser.open(f"file:///{path}")


if __name__ == "__main__":
    main()
