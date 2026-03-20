from __future__ import annotations

import datetime
from enum import Enum
from typing import Literal, get_origin


ScoringMode = Literal["exact", "partial", "structural", "semantic", "skip"]

_EXACT_TYPES = (int, float, bool, datetime.date, datetime.datetime)


def get_field_mode(field_type: type, override: ScoringMode | None = None) -> ScoringMode:
    if override is not None:
        return override

    if field_type is str:
        return "partial"

    if isinstance(field_type, type) and (
        issubclass(field_type, _EXACT_TYPES) or issubclass(field_type, Enum)
    ):
        return "exact"

    origin = get_origin(field_type)
    if origin in (list, dict, set, frozenset):
        return "structural"

    if isinstance(field_type, type) and issubclass(field_type, str):
        return "partial"

    return "structural"
