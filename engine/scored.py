from __future__ import annotations

from typing import TypeVar, Generic, Any

from trendsetter.engine.fields import ScoringMode

T = TypeVar("T")


class Scored(Generic[T]):
    """
    Wraps a model instance with per-field scoring overrides.

    Plain:
        Scored(Invoice(...), number="exact", total="partial")

    Dot notation for nested fields:
        Scored(Invoice(...), address__city="exact", address__country="exact")

    Nested Scored for full control over a sub-object:
        Scored(Invoice(...),
               address=Scored(Address(...), city="exact", country="exact"))
    """

    def __init__(self, item: T, **field_modes: ScoringMode | Scored):
        self.item = item
        self._flat:   dict[str, ScoringMode] = {}
        self._nested: dict[str, Scored] = {}
        self._dot:    dict[str, dict[str, ScoringMode]] = {}

        for key, value in field_modes.items():
            if "__" in key:
                parent, child = key.split("__", 1)
                self._dot.setdefault(parent, {})[child] = value  # type: ignore
            elif isinstance(value, Scored):
                self._nested[key] = value
            else:
                self._flat[key] = value  # type: ignore

    def mode_for(self, field: str) -> ScoringMode | None:
        return self._flat.get(field)

    def nested_for(self, field: str) -> Scored | None:
        if field in self._nested:
            return self._nested[field]
        if field in self._dot:
            nested_item = _get_field(self.item, field)
            if nested_item is not None:
                return Scored(nested_item, **self._dot[field])
        return None


def _get_field(obj: Any, field: str) -> Any:
    if hasattr(obj, field):
        return getattr(obj, field)
    if isinstance(obj, dict):
        return obj.get(field)
    return None
