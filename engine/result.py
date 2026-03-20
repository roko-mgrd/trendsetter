from __future__ import annotations

import json
import os

from pydantic import BaseModel

from trendsetter.engine.models import FieldScore


class ItemResult(BaseModel):
    index: int
    field_scores: list[FieldScore]

    @property
    def score(self) -> float:
        if not self.field_scores:
            return 0.0
        return sum(fs.score for fs in self.field_scores) / len(self.field_scores)


class RunResult(BaseModel):
    test_id: str
    timestamp: str
    run_index: int
    item_results: list[ItemResult]

    @property
    def overall_score(self) -> float:
        if not self.item_results:
            return 0.0
        return sum(ir.score for ir in self.item_results) / len(self.item_results)

    def save(self, results_dir: str) -> str:
        os.makedirs(results_dir, exist_ok=True)
        path = os.path.join(results_dir, f"run_{self.run_index}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.model_dump(), f, indent=2, default=str)
        return path

    @staticmethod
    def next_run_index(results_dir: str) -> int:
        if not os.path.isdir(results_dir):
            return 0
        existing = [
            f for f in os.listdir(results_dir)
            if f.startswith("run_") and f.endswith(".json")
        ]
        if not existing:
            return 0
        indices = []
        for f in existing:
            try:
                idx = int(f.removeprefix("run_").removesuffix(".json"))
                indices.append(idx)
            except ValueError:
                continue
        return max(indices) + 1 if indices else 0
