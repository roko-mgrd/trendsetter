"""
CLI tool to visualize trend test results with colors.

Usage:
    python -m trendsetter.engine.reports.cli_report                                    # show all test IDs
    python -m trendsetter.engine.reports.cli_report aws_procedures_trend               # show latest run
    python -m trendsetter.engine.reports.cli_report aws_procedures_trend --all         # show all runs side-by-side
    python -m trendsetter.engine.reports.cli_report aws_procedures_trend --run 2       # show specific run
    python -m trendsetter.engine.reports.cli_report aws_procedures_trend --trend       # show field trends across runs
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
from pathlib import Path


# ── ANSI colors ───────────────────────────────────────────────────────

class C:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"
    GRAY = "\033[90m"
    BG_RED = "\033[41m"
    BG_GREEN = "\033[42m"
    BG_YELLOW = "\033[43m"


def score_color(score: float) -> str:
    if score >= 0.9:
        return C.GREEN
    if score >= 0.6:
        return C.YELLOW
    return C.RED


def score_bar(score: float, width: int = 20) -> str:
    filled = int(score * width)
    empty = width - filled
    color = score_color(score)
    return f"{color}{'█' * filled}{C.DIM}{'░' * empty}{C.RESET}"


def score_text(score: float) -> str:
    color = score_color(score)
    return f"{color}{score:.2f}{C.RESET}"


# ── Data loading ──────────────────────────────────────────────────────

REPORTS_DIR = Path(__file__).parent.parent.parent / "trends" / "reports"


def list_test_ids() -> list[str]:
    """Walk reports/ recursively and return relative paths of folders containing run_*.json."""
    if not REPORTS_DIR.exists():
        return []
    result = []
    for dirpath, _, filenames in os.walk(REPORTS_DIR):
        if any(f.startswith("run_") and f.endswith(".json") for f in filenames):
            rel = os.path.relpath(dirpath, REPORTS_DIR)
            result.append(rel)
    return sorted(result)


def load_run(results_dir: str | Path, run_index: int) -> dict:
    path = Path(results_dir) / f"run_{run_index}.json"
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_all_runs(results_dir: str | Path) -> list[dict]:
    folder = Path(results_dir)
    if not folder.is_dir():
        return []
    runs = []
    for p in sorted(folder.glob("run_*.json")):
        with open(p, "r", encoding="utf-8") as f:
            runs.append(json.load(f))
    return runs


def get_latest_run_index(results_dir: str | Path) -> int:
    folder = Path(results_dir)
    if not folder.is_dir():
        return 0
    indices = []
    for p in folder.glob("run_*.json"):
        try:
            idx = int(p.stem.removeprefix("run_"))
            indices.append(idx)
        except ValueError:
            continue
    return max(indices) if indices else 0


# ── Display: single run ──────────────────────────────────────────────

def display_run(data: dict):
    test_id = data["test_id"]
    run_idx = data["run_index"]
    timestamp = data["timestamp"]

    # Compute overall
    all_scores = []
    for item in data["item_results"]:
        for fs in item["field_scores"]:
            all_scores.append(fs["score"])
    overall = statistics.mean(all_scores) if all_scores else 0.0

    print()
    print(f"  {C.BOLD}{C.CYAN}╔══════════════════════════════════════════════════════════════╗{C.RESET}")
    print(f"  {C.BOLD}{C.CYAN}║{C.RESET}  {C.BOLD}{test_id}{C.RESET}  run #{run_idx}  {C.DIM}{timestamp}{C.RESET}")
    print(
        f"  {C.BOLD}{C.CYAN}║{C.RESET}  Overall: {score_bar(overall)} {score_text(overall)}")
    print(f"  {C.BOLD}{C.CYAN}╚══════════════════════════════════════════════════════════════╝{C.RESET}")

    for item in data["item_results"]:
        idx = item["index"]
        item_scores = [fs["score"] for fs in item["field_scores"]]
        item_avg = statistics.mean(item_scores) if item_scores else 0.0

        # Get the item name from the 'name' field if it exists
        name_field = next(
            (fs for fs in item["field_scores"] if fs["field_name"] == "name"), None)
        item_label = name_field["expected"][:
                                            50] if name_field and name_field["expected"] else f"Item {idx}"

        print()
        print(
            f"  {C.BOLD}{C.BLUE}┌─ Item {idx}: {item_label}{C.RESET}  {score_text(item_avg)}")

        for fs in item["field_scores"]:
            fname = fs["field_name"]
            fscore = fs["score"]
            expected = fs.get("expected")
            actual = fs.get("actual")

            print(
                f"  {C.BLUE}│{C.RESET}  {score_bar(fscore, 15)} {score_text(fscore)}  {C.BOLD}{fname}{C.RESET}")

            if expected is not None or actual is not None:
                exp_str = _truncate(
                    str(expected), 70) if expected is not None else f"{C.DIM}null{C.RESET}"
                act_str = _truncate(
                    str(actual), 70) if actual is not None else f"{C.DIM}null{C.RESET}"
                if fscore < 1.0:
                    print(
                        f"  {C.BLUE}│{C.RESET}    {C.GREEN}exp: {exp_str}{C.RESET}")
                    print(
                        f"  {C.BLUE}│{C.RESET}    {C.RED}act: {act_str}{C.RESET}")

        print(f"  {C.BLUE}└{'─' * 60}{C.RESET}")

    print()


# ── Display: trend across runs ───────────────────────────────────────

def display_trend(test_id: str, runs: list[dict]):
    n = len(runs)
    run_headers = "  ".join(f"R{r['run_index']}" for r in runs)

    print()
    print(f"  {C.BOLD}{C.MAGENTA}╔══════════════════════════════════════════════════════════════════════════╗{C.RESET}")
    print(
        f"  {C.BOLD}{C.MAGENTA}║{C.RESET}  {C.BOLD}TREND: {test_id}{C.RESET}  ({n} runs)")
    print(f"  {C.BOLD}{C.MAGENTA}╚══════════════════════════════════════════════════════════════════════════╝{C.RESET}")

    # ── Overall scores per run ──
    run_overalls = []
    for run in runs:
        all_scores = [fs["score"] for item in run["item_results"]
                      for fs in item["field_scores"]]
        run_overalls.append(statistics.mean(all_scores) if all_scores else 0.0)

    print()
    print(f"  {C.BOLD}Overall per run:{C.RESET}")
    for i, score in enumerate(run_overalls):
        print(f"    run_{i}: {score_bar(score)} {score_text(score)}")

    if len(run_overalls) >= 2:
        mean_val = statistics.mean(run_overalls)
        std_val = statistics.stdev(run_overalls)
        print(f"    {C.DIM}{'─' * 40}{C.RESET}")
        print(f"    mean: {score_text(mean_val)}  std: {_std_text(std_val)}")

    # ── Per item, per field across all runs ──
    # Determine the max number of items across runs
    max_items = max(len(run["item_results"]) for run in runs)

    for item_idx in range(max_items):
        # Get item label from first run that has this item
        item_label = f"Item {item_idx}"
        for run in runs:
            if item_idx < len(run["item_results"]):
                name_field = next(
                    (fs for fs in run["item_results"][item_idx]
                     ["field_scores"] if fs["field_name"] == "name"),
                    None,
                )
                if name_field and name_field.get("expected"):
                    item_label = _truncate(name_field["expected"], 55)
                    break

        print()
        print(f"  {C.BOLD}{C.BLUE}┌─ Item {item_idx}: {item_label}{C.RESET}")

        # Collect all field names for this item across runs (preserve order from first run)
        field_order: list[str] = []
        seen: set[str] = set()
        for run in runs:
            if item_idx < len(run["item_results"]):
                for fs in run["item_results"][item_idx]["field_scores"]:
                    if fs["field_name"] not in seen:
                        field_order.append(fs["field_name"])
                        seen.add(fs["field_name"])

        # Header row
        run_cols = "  ".join(
            f"{C.DIM}R{r['run_index']:>2}{C.RESET}" for r in runs)
        print(
            f"  {C.BLUE}│{C.RESET}  {'Field':<22}  {run_cols}   {C.DIM}Mean   Std{C.RESET}   Trend")
        print(f"  {C.BLUE}│{C.RESET}  {'─' * (26 + n * 6 + 24)}")

        for fname in field_order:
            # Collect score for this field across all runs
            scores: list[float] = []
            actuals: list[str | None] = []
            for run in runs:
                if item_idx < len(run["item_results"]):
                    fs_match = next(
                        (fs for fs in run["item_results"][item_idx]
                         ["field_scores"] if fs["field_name"] == fname),
                        None,
                    )
                    if fs_match:
                        scores.append(fs_match["score"])
                        actuals.append(fs_match.get("actual"))
                    else:
                        scores.append(0.0)
                        actuals.append(None)
                else:
                    scores.append(0.0)
                    actuals.append(None)

            mean_val = statistics.mean(scores) if scores else 0.0
            std_val = statistics.stdev(scores) if len(scores) >= 2 else 0.0
            stable = std_val <= 0.15
            stability = f"{C.GREEN}●{C.RESET}" if stable else f"{C.RED}●{C.RESET}"

            score_cols = "  ".join(f"{score_text(s):>13}" for s in scores)
            sparkline = _sparkline(scores)

            print(
                f"  {C.BLUE}│{C.RESET}  {stability} {fname:<20}  "
                f"{score_cols}  "
                f"{score_text(mean_val):>13}  {_std_text(std_val):>13}   "
                f"{sparkline}"
            )

            # Show expected vs varying actuals for fields that aren't perfect
            if mean_val < 1.0:
                # Get expected from any run
                expected_str = None
                for run in runs:
                    if item_idx < len(run["item_results"]):
                        fs_match = next(
                            (fs for fs in run["item_results"][item_idx]
                             ["field_scores"] if fs["field_name"] == fname),
                            None,
                        )
                        if fs_match and fs_match.get("expected") is not None:
                            expected_str = fs_match["expected"]
                            break

                print(
                    f"  {C.BLUE}│{C.RESET}      {C.GREEN}exp: {_truncate(str(expected_str), 80)}{C.RESET}")

                # Show unique actuals
                unique_actuals = list(dict.fromkeys(str(a)
                                      for a in actuals if a is not None))
                for ua in unique_actuals[:3]:
                    print(
                        f"  {C.BLUE}│{C.RESET}      {C.RED}act: {_truncate(ua, 80)}{C.RESET}")

        print(f"  {C.BLUE}└{'─' * 70}{C.RESET}")

    # ── Summary table ──
    print()
    print(f"  {C.BOLD}Field summary (averaged across all items):{C.RESET}")
    print(f"  {'─' * 62}")
    print(f"  {C.DIM}{'Field':<25} {'Mean':>6} {'Std':>6} {'Min':>6} {'Max':>6}  Sparkline{C.RESET}")
    print(f"  {'─' * 62}")

    field_scores_map: dict[str, list[float]] = {}
    for run in runs:
        run_field_sums: dict[str, list[float]] = {}
        for item in run["item_results"]:
            for fs in item["field_scores"]:
                run_field_sums.setdefault(
                    fs["field_name"], []).append(fs["score"])
        for fname, field_scores in run_field_sums.items():
            field_scores_map.setdefault(fname, []).append(
                statistics.mean(field_scores))

    for fname, scores in sorted(field_scores_map.items()):
        mean_val = statistics.mean(scores)
        std_val = statistics.stdev(scores) if len(scores) >= 2 else 0.0
        min_val = min(scores)
        max_val = max(scores)
        stable = std_val <= 0.15
        stability = f"{C.GREEN}●{C.RESET}" if stable else f"{C.RED}●{C.RESET}"
        sparkline = _sparkline(scores)
        print(
            f"  {stability} {fname:<23} "
            f"{score_text(mean_val):>15} "
            f"{_std_text(std_val):>15} "
            f"{score_text(min_val):>15} "
            f"{score_text(max_val):>15}  "
            f"{sparkline}"
        )

    print(f"  {'─' * 62}")
    print(f"  {C.GREEN}● stable (std ≤ 0.15){C.RESET}   {C.RED}● unstable (std > 0.15){C.RESET}")
    print()


# ── Display: all runs comparison ─────────────────────────────────────

def display_all(test_id: str, runs: list[dict]):
    for run in runs:
        display_run(run)


# ── Helpers ───────────────────────────────────────────────────────────

def _truncate(text: str, max_len: int) -> str:
    if len(text) <= max_len:
        return text
    return text[:max_len - 3] + "..."


def _std_text(std: float) -> str:
    if std <= 0.05:
        return f"{C.GREEN}{std:.3f}{C.RESET}"
    if std <= 0.15:
        return f"{C.YELLOW}{std:.3f}{C.RESET}"
    return f"{C.RED}{std:.3f}{C.RESET}"


SPARK_CHARS = "▁▂▃▄▅▆▇█"


def _sparkline(values: list[float]) -> str:
    if not values:
        return ""
    parts = []
    for v in values:
        idx = min(int(v * (len(SPARK_CHARS) - 1)), len(SPARK_CHARS) - 1)
        color = score_color(v)
        parts.append(f"{color}{SPARK_CHARS[idx]}{C.RESET}")
    return "".join(parts)


# ── CLI ───────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Visualize trend test results")
    parser.add_argument("test_id", nargs="?", help="Test ID to display")
    parser.add_argument("--run", type=int, help="Specific run index to show")
    parser.add_argument("--all", action="store_true", help="Show all runs")
    parser.add_argument("--trend", action="store_true",
                        help="Show field trends across runs")
    args = parser.parse_args()

    if not args.test_id:
        ids = list_test_ids()
        if not ids:
            print(f"  {C.DIM}No reports found in {REPORTS_DIR}{C.RESET}")
            return
        print(f"\n  {C.BOLD}Available test IDs:{C.RESET}")
        for tid in ids:
            folder = REPORTS_DIR / tid
            runs = load_all_runs(folder)
            print(f"    {C.CYAN}{tid}{C.RESET}  ({len(runs)} runs)")
        print()
        return

    test_id = args.test_id
    folder = REPORTS_DIR / test_id
    if not folder.exists():
        print(f"  {C.RED}No reports found for '{test_id}'{C.RESET}")
        return

    if args.trend:
        runs = load_all_runs(folder)
        display_trend(test_id, runs)
    elif args.all:
        runs = load_all_runs(folder)
        display_all(test_id, runs)
    else:
        run_idx = args.run if args.run is not None else get_latest_run_index(
            folder)
        try:
            data = load_run(folder, run_idx)
        except FileNotFoundError:
            print(f"  {C.RED}Run {run_idx} not found for '{test_id}'{C.RESET}")
            return
        display_run(data)


if __name__ == "__main__":
    main()
