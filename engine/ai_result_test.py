from __future__ import annotations

import datetime
import inspect
import os
import statistics
from pathlib import Path
from typing import Generic, TypeVar, Any, get_type_hints, get_origin, get_args, Union

from trendsetter.engine.fields import ScoringMode, get_field_mode
from trendsetter.engine.scored import Scored, _get_field
from trendsetter.engine.scorers import exact_score, partial_score, structural_score, semantic_score
from trendsetter.engine.result import ItemResult, RunResult
from trendsetter.engine.models import FieldScore

T = TypeVar("T")

# Anchor: trendsetter/trends/ directory
_TREND_ROOT = Path(__file__).resolve().parent.parent / "trends"


class AIResultTest(Generic[T]):
    test_id:     str = ""
    mock_input:  Any = None
    results_dir: str = ""

    async def get_expected(self) -> Any:
        raise NotImplementedError

    async def get_actual(self, mock_input: Any) -> Any:
        raise NotImplementedError

    def _get_results_dir(self) -> str:
        """Derive report folder by mirroring test file path under reports/.

        Test at:  tests/trend/application/widgets/case_data/{id}/{v}/test.py
        Reports:  tests/trend/reports/application/widgets/case_data/{id}/{v}/
        """
        if self.results_dir:
            return self.results_dir

        test_file = Path(inspect.getfile(type(self))).resolve()
        try:
            rel = test_file.parent.relative_to(_TREND_ROOT)
        except ValueError:
            return str(_TREND_ROOT / "reports")

        return str(_TREND_ROOT / "reports" / rel)

    def score_item(
        self,
        index: int,
        expected_entry: T | Scored[T],
        actual_item: T | None,
    ) -> ItemResult:
        scores = _score_object(
            expected_entry=expected_entry,
            actual_item=actual_item,
            prefix="",
        )
        return ItemResult(index=index, field_scores=scores)

    async def run_scores(self):
        expected = await self.get_expected()
        actual = await self.get_actual(self.mock_input)
        tid = self.test_id or type(self).__name__
        results_dir = self._get_results_dir()

        item_results: list[ItemResult] = []
        if isinstance(expected, list):
            actual_items = actual if isinstance(actual, list) else [actual]
            pairs = _align_items(expected, actual_items, self.score_item)
            for idx, (exp, act) in enumerate(pairs):
                item_results.append(self.score_item(idx, exp, act))
        else:
            scores = _score_object(
                expected_entry=expected,
                actual_item=actual,
                prefix="",
            )
            item_results.append(ItemResult(index=0, field_scores=scores))

        run = RunResult(
            test_id=tid,
            timestamp=datetime.datetime.utcnow().isoformat(),
            run_index=RunResult.next_run_index(results_dir),
            item_results=item_results,
        )
        path = run.save(results_dir)
        print(
            f"\n[ai_snapshot] {tid}  overall={run.overall_score:.2f}  → {path}")

        # Print colored trend report to console
        from trendsetter.engine.reports.cli_report import display_trend, load_all_runs
        runs = load_all_runs(results_dir)
        if runs:
            display_trend(tid, runs)

        # Generate HTML report
        from trendsetter.engine.reports.html_report import generate_html_report
        html_path = generate_html_report(tid, results_dir)
        if html_path:
            print(f"[html_report] → {html_path}")


def _align_items(
    expected_list: list,
    actual_list: list,
    score_fn,
) -> list[tuple[Any, Any | None]]:
    """Best-match alignment between expected and actual items.

    Builds an NxM score matrix, then greedily pairs each expected item
    with the highest-scoring unmatched actual item. Unmatched expected
    items are paired with None (scoring 0.0).

    Returns a list of (expected, actual_or_None) tuples, one per expected item.
    """
    n_exp = len(expected_list)
    n_act = len(actual_list)

    if n_exp == 0:
        return []

    if n_act == 0:
        return [(exp, None) for exp in expected_list]

    # Build score matrix: score_matrix[i][j] = overall score of expected[i] vs actual[j]
    score_matrix: list[list[float]] = []
    for i, exp in enumerate(expected_list):
        row: list[float] = []
        for j, act in enumerate(actual_list):
            item_result = score_fn(0, exp, act)
            row.append(item_result.score)
        score_matrix.append(row)

    # Greedy assignment: pick the highest score globally, assign, repeat
    used_exp: set[int] = set()
    used_act: set[int] = set()
    pairs: dict[int, int] = {}  # exp_idx -> act_idx

    # Flatten all (score, exp_idx, act_idx) and sort descending
    candidates = sorted(
        (
            (score_matrix[i][j], i, j)
            for i in range(n_exp)
            for j in range(n_act)
        ),
        reverse=True,
    )

    for score, i, j in candidates:
        if i in used_exp or j in used_act:
            continue
        pairs[i] = j
        used_exp.add(i)
        used_act.add(j)
        if len(pairs) == min(n_exp, n_act):
            break

    # Build result: one tuple per expected item, in original order
    result: list[tuple[Any, Any | None]] = []
    for i, exp in enumerate(expected_list):
        if i in pairs:
            result.append((exp, actual_list[pairs[i]]))
        else:
            result.append((exp, None))

    return result


def _score_object(
    expected_entry: Any,
    actual_item: Any,
    prefix: str,
) -> list[FieldScore]:
    if isinstance(expected_entry, Scored):
        expected_item = expected_entry.item
        scored_wrapper = expected_entry
    else:
        expected_item = expected_entry
        scored_wrapper = None

    try:
        hints = get_type_hints(type(expected_item))
    except Exception:
        hints = {}

    exp_values = _field_values(expected_item)
    act_values = _field_values(actual_item) if actual_item is not None else {}

    scores: list[FieldScore] = []

    for field_name, expected_val in exp_values.items():
        full_name = f"{prefix}{field_name}" if prefix else field_name
        raw_hint = hints.get(field_name)
        base_type = _unwrap_type(raw_hint) if raw_hint else type(expected_val)

        nested_scored = scored_wrapper.nested_for(
            field_name) if scored_wrapper else None
        actual_val = act_values.get(field_name)

        if _is_model(expected_val) or nested_scored is not None:
            nested_entry = nested_scored if nested_scored is not None else expected_val
            nested_actual = actual_val
            child_scores = _score_object(
                expected_entry=nested_entry,
                actual_item=nested_actual,
                prefix=f"{full_name}.",
            )
            scores.extend(child_scores)
        elif _is_scorable_list(expected_val):
            actual_list = actual_val if isinstance(actual_val, list) else []
            for j, exp_item in enumerate(expected_val):
                act_item = actual_list[j] if j < len(actual_list) else None
                child_scores = _score_object(
                    expected_entry=exp_item,
                    actual_item=act_item,
                    prefix=f"{full_name}[{j}].",
                )
                scores.extend(child_scores)
        else:
            override = scored_wrapper.mode_for(
                field_name) if scored_wrapper else None
            mode: ScoringMode = override if override else get_field_mode(
                base_type, None)

            if mode == "skip":
                continue
            elif mode == "exact":
                scores.append(exact_score(full_name, expected_val, actual_val))
            elif mode == "partial":
                scores.append(partial_score(
                    full_name, expected_val, actual_val))
            elif mode == "semantic":
                scores.append(semantic_score(
                    full_name, expected_val, actual_val))
            else:
                scores.append(structural_score(
                    full_name, expected_val, actual_val))

    return scores


def _is_model(obj: Any) -> bool:
    return (
        hasattr(type(obj), "model_fields") or
        hasattr(obj, "__fields__") or
        hasattr(obj, "__dataclass_fields__")
    )


def _is_scorable_list(val: Any) -> bool:
    """Check if value is a non-empty list containing model objects or Scored wrappers."""
    if not isinstance(val, list) or not val:
        return False
    first = val[0]
    return isinstance(first, Scored) or _is_model(first)


def _field_values(obj: Any) -> dict[str, Any]:
    if obj is None:
        return {}
    if isinstance(obj, dict):
        return obj
    cls = type(obj)
    if hasattr(cls, "model_fields"):
        return {name: getattr(obj, name) for name in cls.model_fields}
    if hasattr(obj, "__fields__"):
        return {name: getattr(obj, name) for name in obj.__fields__}
    if hasattr(obj, "__dataclass_fields__"):
        return {name: getattr(obj, name) for name in obj.__dataclass_fields__}
    return vars(obj)


def _unwrap_type(hint: Any) -> type:
    if get_origin(hint) is Union:
        inner = [a for a in get_args(hint) if a is not type(None)]
        if inner:
            return inner[0]
    return hint
