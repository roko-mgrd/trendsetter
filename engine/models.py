from pydantic import BaseModel


class FieldScore(BaseModel):
    field_name: str
    score: float  # 0.0–1.0
    expected: str | None = None
    actual: str | None = None
