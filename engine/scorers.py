from __future__ import annotations

import json
from typing import Any

from trendsetter.engine.models import FieldScore


# ── Lazy-loaded sentence-transformer model ────────────────────────────

_st_model = None


def _get_st_model():
    global _st_model
    if _st_model is None:
        from sentence_transformers import SentenceTransformer
        _st_model = SentenceTransformer("all-MiniLM-L6-v2")
    return _st_model


def exact_score(field_name: str, expected: Any, actual: Any) -> FieldScore:
    exp_str = _to_str(expected)
    act_str = _to_str(actual)
    if expected is None and actual is None:
        return FieldScore(field_name=field_name, score=1.0, expected=exp_str, actual=act_str)
    if expected is None or actual is None:
        return FieldScore(field_name=field_name, score=0.0, expected=exp_str, actual=act_str)

    score = 1.0 if _normalize(expected) == _normalize(actual) else 0.0
    return FieldScore(field_name=field_name, score=score, expected=exp_str, actual=act_str)


def partial_score(field_name: str, expected: Any, actual: Any) -> FieldScore:
    exp_str = _to_str(expected)
    act_str = _to_str(actual)
    if expected is None and actual is None:
        return FieldScore(field_name=field_name, score=1.0, expected=exp_str, actual=act_str)
    if expected is None or actual is None:
        return FieldScore(field_name=field_name, score=0.0, expected=exp_str, actual=act_str)

    score = _token_f1(str(expected), str(actual))
    return FieldScore(field_name=field_name, score=score, expected=exp_str, actual=act_str)


def structural_score(field_name: str, expected: Any, actual: Any) -> FieldScore:
    exp_str = _to_str(expected)
    act_str = _to_str(actual)
    if expected is None and actual is None:
        return FieldScore(field_name=field_name, score=1.0, expected=exp_str, actual=act_str)
    if expected is None or actual is None:
        return FieldScore(field_name=field_name, score=0.0, expected=exp_str, actual=act_str)

    if isinstance(expected, (list, tuple, set, frozenset)):
        score = _jaccard(expected, actual)
    elif isinstance(expected, dict):
        score = _dict_overlap(expected, actual)
    else:
        score = 1.0 if _serialize(expected) == _serialize(actual) else 0.0

    return FieldScore(field_name=field_name, score=score, expected=exp_str, actual=act_str)


def semantic_score(field_name: str, expected: Any, actual: Any) -> FieldScore:
    """Score two text strings using sentence-transformer cosine similarity."""
    exp_str = _to_str(expected)
    act_str = _to_str(actual)
    if expected is None and actual is None:
        return FieldScore(field_name=field_name, score=1.0, expected=exp_str, actual=act_str)
    if expected is None or actual is None:
        return FieldScore(field_name=field_name, score=0.0, expected=exp_str, actual=act_str)

    model = _get_st_model()
    embeddings = model.encode(
        [str(expected), str(actual)], normalize_embeddings=True)
    cosine_sim = float(embeddings[0] @ embeddings[1])
    score = max(0.0, cosine_sim)  # clamp negatives to 0
    return FieldScore(field_name=field_name, score=score, expected=exp_str, actual=act_str)


def _to_str(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if isinstance(value, (list, dict, tuple, set, frozenset)):
        return _serialize(value)
    return str(value)


def _normalize(value: Any) -> str:
    return str(value).strip().lower()


def _token_f1(expected: str, actual: str) -> float:
    expected_tokens = set(expected.lower().split())
    actual_tokens = set(actual.lower().split())

    if not expected_tokens and not actual_tokens:
        return 1.0
    if not expected_tokens or not actual_tokens:
        return 0.0

    common = expected_tokens & actual_tokens
    precision = len(common) / len(actual_tokens)
    recall = len(common) / len(expected_tokens)

    if precision + recall == 0:
        return 0.0

    return 2 * precision * recall / (precision + recall)


def _serialize(obj: Any) -> str:
    if hasattr(obj, "model_dump"):
        return json.dumps(obj.model_dump(), sort_keys=True, default=str)
    return json.dumps(obj, sort_keys=True, default=str)


def _jaccard(expected: Any, actual: Any) -> float:
    expected_set = {_serialize(item) for item in expected}
    actual_set = {_serialize(item) for item in actual}

    if not expected_set and not actual_set:
        return 1.0

    union = expected_set | actual_set
    if not union:
        return 1.0

    intersection = expected_set & actual_set
    return len(intersection) / len(union)


def _dict_overlap(expected: dict, actual: Any) -> float:
    if not isinstance(actual, dict):
        return 0.0

    all_keys = set(expected.keys()) | set(actual.keys())
    if not all_keys:
        return 1.0

    matching = sum(
        1 for k in all_keys
        if k in expected and k in actual and _serialize(expected[k]) == _serialize(actual[k])
    )
    return matching / len(all_keys)
