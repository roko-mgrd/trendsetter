"""
HTML report generator for trend test results.

Generates a self-contained report.html in the results directory after each run.
Uses inline CSS and inline Chart.js (via CDN) for graphs — no extra dependencies.
"""

from __future__ import annotations

import json
import os
import statistics
from pathlib import Path


def generate_html_report(test_id: str, results_dir: str | Path) -> str:
    """Load all runs from results_dir and write report.html. Returns the path."""
    folder = Path(results_dir)
    runs = _load_all_runs(folder)
    if not runs:
        return ""

    html = _build_html(test_id, runs)
    out_path = folder / "report.html"
    out_path.write_text(html, encoding="utf-8")
    return str(out_path)


# ── Data loading (duplicated to keep this module self-contained) ─────

def _load_all_runs(folder: Path) -> list[dict]:
    if not folder.is_dir():
        return []
    result = []
    for p in sorted(folder.glob("run_*.json")):
        with open(p, "r", encoding="utf-8") as f:
            result.append(json.load(f))
    return result


# ── HTML builder ─────────────────────────────────────────────────────

def _build_html(test_id: str, runs: list[dict]) -> str:
    content = _build_report_content(test_id, runs)
    return "\n".join([
        _html_head(test_id),
        content,
        _html_footer(),
    ])


def _build_report_content(test_id: str, runs: list[dict], prefix: str = "") -> str:
    """Build the report body (no <html>/<head>/<body> wrapper).

    When *prefix* is provided every canvas id is prefixed to avoid
    collisions when multiple reports are embedded in a single page.
    """
    n = len(runs)
    run_labels = [f"Run {r['run_index']}" for r in runs]

    # Overall scores per run
    overall_scores = []
    for run in runs:
        all_scores = [
            fs["score"]
            for item in run["item_results"]
            for fs in item["field_scores"]
        ]
        overall_scores.append(statistics.mean(
            all_scores) if all_scores else 0.0)

    # Per-field scores across runs (averaged across items)
    field_scores_map: dict[str, list[float]] = {}
    for run in runs:
        run_field_sums: dict[str, list[float]] = {}
        for item in run["item_results"]:
            for fs in item["field_scores"]:
                run_field_sums.setdefault(
                    fs["field_name"], []).append(fs["score"])
        for fname, scores in run_field_sums.items():
            field_scores_map.setdefault(
                fname, []).append(statistics.mean(scores))

    # Per-item scores across runs
    max_items = max(len(run["item_results"]) for run in runs)
    item_data = []
    for item_idx in range(max_items):
        label = f"Item {item_idx}"
        for run in runs:
            if item_idx < len(run["item_results"]):
                name_field = next(
                    (fs for fs in run["item_results"][item_idx]["field_scores"]
                     if fs["field_name"] == "name"),
                    None,
                )
                if name_field and name_field.get("expected"):
                    label = name_field["expected"][:60]
                    break

        scores_per_run = []
        for run in runs:
            if item_idx < len(run["item_results"]):
                item_scores = [fs["score"]
                               for fs in run["item_results"][item_idx]["field_scores"]]
                scores_per_run.append(statistics.mean(
                    item_scores) if item_scores else 0.0)
            else:
                scores_per_run.append(0.0)
        item_data.append({"label": label, "scores": scores_per_run})

    # Latest run detail
    latest = runs[-1]
    latest_idx = latest["run_index"]
    latest_ts = latest["timestamp"]
    latest_overall = overall_scores[-1]

    # Build sections
    parts = [
        _html_header(test_id, n, latest_idx, latest_ts, latest_overall),
        _html_overall_trend(run_labels, overall_scores, prefix),
        _html_flex_row(
            _html_field_trends(run_labels, field_scores_map, prefix),
            _html_item_trends(run_labels, item_data, prefix),
        ),
        _html_flex_row(
            _html_field_mean_chart(field_scores_map, prefix),
            _html_field_stability(field_scores_map),
        ),
        _html_run_detail(runs, overall_scores, prefix),
    ]
    return "\n".join(parts)


# ── HTML sections ────────────────────────────────────────────────────

def _html_head(test_id: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Trend Report — {_esc(test_id)}</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4"></script>
<style>
  :root {{
    --bg: #0d1117; --card: #161b22; --border: #30363d;
    --text: #e6edf3; --dim: #8b949e; --green: #3fb950;
    --yellow: #d29922; --red: #f85149; --blue: #58a6ff;
    --purple: #bc8cff;
  }}
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ background: var(--bg); color: var(--text); font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif; padding: 24px; }}
  .container {{ max-width: 1200px; margin: 0 auto; }}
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
  .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }}
  .flex-row {{ display: flex; gap: 20px; margin-bottom: 4px; }}
  .flex-row > .flex-col {{ flex: 1; min-width: 0; }}
  .stable {{ color: var(--green); }}
  .unstable {{ color: var(--red); }}
  .diff-exp {{ color: var(--green); font-size: 0.8rem; }}
  .diff-act {{ color: var(--red); font-size: 0.8rem; }}
  select {{ background: var(--card); color: var(--text); border: 1px solid var(--border); border-radius: 6px; padding: 6px 12px; font-size: 0.9rem; cursor: pointer; }}
  select:focus {{ outline: 1px solid var(--blue); }}
  @media (max-width: 768px) {{ .grid-2 {{ grid-template-columns: 1fr; }} .flex-row {{ flex-direction: column; }} }}
</style>
</head>
<body>
<div class="container">"""


def _html_header(test_id: str, n: int, latest_idx: int, ts: str, overall: float) -> str:
    badge_cls = "score-green" if overall >= 0.9 else (
        "score-yellow" if overall >= 0.6 else "score-red")
    return f"""
<h1>📊 {_esc(test_id)}</h1>
<p class="meta">{n} run{"s" if n != 1 else ""} · Latest: run_{latest_idx} · {_esc(ts)}</p>
<span class="score-badge {badge_cls}">Overall: {overall:.2%}</span>"""


def _html_overall_trend(labels: list[str], scores: list[float], prefix: str = "") -> str:
    cid = f"{prefix}overallChart"
    return f"""
<h2>Overall Score Trend</h2>
<div class="card">
  <div class="chart-container">
    <canvas id="{cid}"></canvas>
  </div>
</div>
<script>
new Chart(document.getElementById('{cid}'), {{
  type: 'line',
  data: {{
    labels: {json.dumps(labels)},
    datasets: [{{
      label: 'Overall Score',
      data: {json.dumps([round(s, 4) for s in scores])},
      borderColor: '#58a6ff',
      backgroundColor: 'rgba(88,166,255,0.1)',
      fill: true,
      tension: 0.3,
      pointRadius: 5,
      pointBackgroundColor: {json.dumps([_score_hex(s) for s in scores])},
    }}]
  }},
  options: {{
    responsive: true, maintainAspectRatio: false,
    scales: {{ y: {{ min: 0, max: 1, ticks: {{ color: '#8b949e', callback: v => (v*100).toFixed(0)+'%' }}, grid: {{ color: '#30363d' }} }}, x: {{ ticks: {{ color: '#8b949e' }}, grid: {{ color: '#30363d' }} }} }},
    plugins: {{ legend: {{ display: false }} }}
  }}
}});
</script>"""


def _html_field_trends(labels: list[str], field_scores: dict[str, list[float]], prefix: str = "") -> str:
    datasets = []
    colors = [
        "#58a6ff", "#3fb950", "#d29922", "#f85149", "#bc8cff",
        "#f0883e", "#a5d6ff", "#7ee787", "#ffd33d", "#ff7b72",
        "#d2a8ff", "#ffa657", "#79c0ff", "#56d364", "#e3b341",
    ]
    for i, (fname, scores) in enumerate(sorted(field_scores.items())):
        color = colors[i % len(colors)]
        datasets.append({
            "label": fname,
            "data": [round(s, 4) for s in scores],
            "borderColor": color,
            "backgroundColor": "transparent",
            "tension": 0.3,
            "pointRadius": 3,
            "borderWidth": 2,
        })

    cid = f"{prefix}fieldChart"
    return f"""
<h2>Field Score Trends</h2>
<div class="card">
  <div class="chart-container">
    <canvas id="{cid}"></canvas>
  </div>
</div>
<script>
new Chart(document.getElementById('{cid}'), {{
  type: 'line',
  data: {{
    labels: {json.dumps(labels)},
    datasets: {json.dumps(datasets)}
  }},
  options: {{
    responsive: true, maintainAspectRatio: false,
    scales: {{ y: {{ min: 0, max: 1, ticks: {{ color: '#8b949e', callback: v => (v*100).toFixed(0)+'%' }}, grid: {{ color: '#30363d' }} }}, x: {{ ticks: {{ color: '#8b949e' }}, grid: {{ color: '#30363d' }} }} }},
    plugins: {{ legend: {{ labels: {{ color: '#e6edf3', font: {{ size: 11 }} }}, position: 'bottom' }} }}
  }}
}});
</script>"""


def _html_item_trends(labels: list[str], item_data: list[dict], prefix: str = "") -> str:
    datasets = []
    colors = [
        "#58a6ff", "#3fb950", "#d29922", "#f85149", "#bc8cff",
        "#f0883e", "#a5d6ff", "#7ee787", "#ffd33d", "#ff7b72",
    ]
    for i, item in enumerate(item_data):
        color = colors[i % len(colors)]
        datasets.append({
            "label": item["label"][:40],
            "data": [round(s, 4) for s in item["scores"]],
            "borderColor": color,
            "backgroundColor": "transparent",
            "tension": 0.3,
            "pointRadius": 3,
            "borderWidth": 2,
        })

    cid = f"{prefix}itemChart"
    return f"""
<h2>Per-Item Score Trends</h2>
<div class="card">
  <div class="chart-container">
    <canvas id="{cid}"></canvas>
  </div>
</div>
<script>
new Chart(document.getElementById('{cid}'), {{
  type: 'line',
  data: {{
    labels: {json.dumps(labels)},
    datasets: {json.dumps(datasets)}
  }},
  options: {{
    responsive: true, maintainAspectRatio: false,
    scales: {{ y: {{ min: 0, max: 1, ticks: {{ color: '#8b949e', callback: v => (v*100).toFixed(0)+'%' }}, grid: {{ color: '#30363d' }} }}, x: {{ ticks: {{ color: '#8b949e' }}, grid: {{ color: '#30363d' }} }} }},
    plugins: {{ legend: {{ labels: {{ color: '#e6edf3', font: {{ size: 11 }} }}, position: 'bottom' }} }}
  }}
}});
</script>"""


def _html_latest_run_detail(run: dict) -> str:
    return _build_run_detail_table(run)


def _build_run_detail_table(run: dict) -> str:
    rows = []
    for item in run["item_results"]:
        idx = item["index"]
        name_field = next(
            (fs for fs in item["field_scores"]
             if fs["field_name"] == "name"), None
        )
        item_label = _esc(name_field["expected"][:60]) if name_field and name_field.get(
            "expected") else f"Item {idx}"

        for fs in item["field_scores"]:
            score = fs["score"]
            color_cls = "stable" if score >= 0.9 else (
                "" if score >= 0.6 else "unstable")
            exp = _esc(str(fs.get("expected", ""))[:80])
            act = _esc(str(fs.get("actual", ""))[:80])

            diff_html = ""
            if score < 1.0 and (exp or act):
                diff_html = f'<br><span class="diff-exp">exp: {exp}</span><br><span class="diff-act">act: {act}</span>'

            rows.append(
                f'<tr><td>{item_label}</td><td>{_esc(fs["field_name"])}</td>'
                f'<td class="score-cell {color_cls}">{score:.2%}</td>'
                f'<td>{diff_html}</td></tr>'
            )
            item_label = ""  # only show label on first row

    return (
        '<table>'
        '<thead><tr><th>Item</th><th>Field</th><th>Score</th><th>Diff</th></tr></thead>'
        f'<tbody>{"".join(rows)}</tbody>'
        '</table>'
    )


def _html_run_detail(runs: list[dict], overall_scores: list[float], prefix: str = "") -> str:
    """Run detail section with a dropdown to select any run."""
    select_id = f"{prefix}runSelect"
    fn_name = f"switchRun_{prefix}" if prefix else "switchRun"

    options = []
    for i, run in enumerate(runs):
        idx = run["run_index"]
        score_pct = f"{overall_scores[i]:.0%}" if i < len(
            overall_scores) else ""
        selected = " selected" if i == len(runs) - 1 else ""
        options.append(
            f'<option value="{i}"{selected}>Run {idx} — {score_pct}</option>')

    # Pre-render each run's table as a hidden div
    panels = []
    for i, run in enumerate(runs):
        display = "block" if i == len(runs) - 1 else "none"
        table_html = _build_run_detail_table(run)
        panels.append(
            f'<div class="{prefix}run-panel" id="{prefix}runPanel{i}" style="display:{display}">'
            f'{table_html}</div>'
        )

    return f"""
<h2>Run Detail
  <select id="{select_id}" onchange="{fn_name}(this.value)" style="margin-left:12px;">
    {"".join(options)}
  </select>
</h2>
<div class="card" style="overflow-x:auto;">
  {"".join(panels)}
</div>
<script>
function {fn_name}(idx) {{
  document.querySelectorAll('.{prefix}run-panel').forEach(p => p.style.display = 'none');
  document.getElementById('{prefix}runPanel' + idx).style.display = 'block';
}}
</script>"""


def _html_field_mean_chart(field_scores: dict[str, list[float]], prefix: str = "") -> str:
    """Horizontal bar chart of mean scores per field."""
    fields_sorted = sorted(field_scores.items(),
                           key=lambda x: statistics.mean(x[1]))
    field_names = [f for f, _ in fields_sorted]
    field_means = [round(statistics.mean(s), 4) for _, s in fields_sorted]
    bar_colors = [_score_hex(m) for m in field_means]

    cid = f"{prefix}fieldBarChart"

    return f"""
<h2>Field Scores (Mean)</h2>
<div class="card">
  <div class="chart-container">
    <canvas id="{cid}"></canvas>
  </div>
</div>
<script>
new Chart(document.getElementById('{cid}'), {{
  type: 'bar',
  data: {{
    labels: {json.dumps(field_names)},
    datasets: [{{
      label: 'Mean Score',
      data: {json.dumps(field_means)},
      backgroundColor: {json.dumps(bar_colors)},
      borderRadius: 4,
    }}]
  }},
  options: {{
    responsive: true, maintainAspectRatio: false,
    indexAxis: 'y',
    scales: {{ x: {{ min: 0, max: 1, ticks: {{ color: '#8b949e', callback: v => (v*100).toFixed(0)+'%' }}, grid: {{ color: '#30363d' }} }}, y: {{ ticks: {{ color: '#e6edf3', font: {{ size: 10 }} }}, grid: {{ display: false }} }} }},
    plugins: {{ legend: {{ display: false }} }}
  }}
}});
</script>"""


def _html_field_stability(field_scores: dict[str, list[float]]) -> str:
    rows = []
    for fname, scores in sorted(field_scores.items()):
        mean_val = statistics.mean(scores)
        std_val = statistics.stdev(scores) if len(scores) >= 2 else 0.0
        min_val = min(scores)
        max_val = max(scores)
        stable = std_val <= 0.15
        indicator = '<span class="stable">● stable</span>' if stable else '<span class="unstable">● unstable</span>'
        color_cls = "stable" if mean_val >= 0.9 else (
            "" if mean_val >= 0.6 else "unstable")
        rows.append(
            f'<tr><td>{indicator}</td><td>{_esc(fname)}</td>'
            f'<td class="score-cell {color_cls}">{mean_val:.2%}</td>'
            f'<td class="score-cell">{std_val:.3f}</td>'
            f'<td class="score-cell">{min_val:.2%}</td>'
            f'<td class="score-cell">{max_val:.2%}</td></tr>'
        )

    return f"""
<h2>Field Stability</h2>
<div class="card" style="overflow-x:auto;">
  <table>
    <thead><tr><th></th><th>Field</th><th>Mean</th><th>Std</th><th>Min</th><th>Max</th></tr></thead>
    <tbody>{"".join(rows)}</tbody>
  </table>
</div>"""


def _html_flex_row(left: str, right: str) -> str:
    """Wrap two HTML sections side-by-side in a flex row."""
    return f"""
<div class="flex-row">
  <div class="flex-col">{left}</div>
  <div class="flex-col">{right}</div>
</div>"""


def _html_footer() -> str:
    return """
</div>
</body>
</html>"""


# ── Helpers ──────────────────────────────────────────────────────────

def _esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def _score_hex(score: float) -> str:
    if score >= 0.9:
        return "#3fb950"
    if score >= 0.6:
        return "#d29922"
    return "#f85149"
