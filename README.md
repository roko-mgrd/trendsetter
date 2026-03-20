# Trendsetter

A scoring and benchmarking engine for tracking AI extraction quality over time.
It compares AI service outputs against hand-verified ground truth, scores each
field individually, and generates trend reports to detect regressions or
improvements across runs.

## Purpose

When AI models extract structured data from medical documents (procedures,
diagnoses, etc.), outputs are non-deterministic. Trendsetter solves this by:

- Defining **expected outputs** (ground truth) with per-field scoring strategies
- Running the AI extraction and comparing actual vs expected
- Scoring each field using the appropriate method (exact match, semantic
  similarity, token overlap, etc.)
- Persisting results as JSON so scores can be tracked across multiple runs
- Generating CLI, HTML, and dashboard reports to visualize trends and detect
  instability

## Setup

```bash
# Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\activate      # Windows
# source .venv/bin/activate  # Linux/macOS

# Install in editable mode with dev dependencies
pip install -e ".[dev]"
```

## Structure

```txt
trendsetter/
├── engine/                  # Core scoring framework
│   ├── ai_result_test.py    # Base class for trend tests (AIResultTest)
│   ├── fields.py            # ScoringMode types and auto-detection
│   ├── models.py            # FieldScore model
│   ├── result.py            # ItemResult, RunResult (persistence)
│   ├── scored.py            # Scored[T] wrapper for per-field overrides
│   ├── scorers.py           # exact, partial, structural, semantic scorers
│   └── reports/             # Report generators
│       ├── cli_report.py    # Colored terminal output
│       ├── html_report.py   # Per-trend HTML report with charts
│       ├── dashboard.py     # Aggregated HTML dashboard across all trends
│       └── __main__.py      # Entry point for `python -m trendsetter.engine.reports`
├── example_service/         # Example AI service implementation
│   └── infrastructure/
│       ├── mock_ai_service.py      # AWS Bedrock client (BaseAiService, MockAiService)
│       └── mock_service_models.py  # Pydantic models (ProcedureResponseModel, etc.)
└── trends/                  # Trend test definitions (example using the engine)
    ├── infrastructure/      # Trends organized by layer
    │   └── mock_ai_service/
    │       └── get_procedures/
    │           └── test_get_procedures_trend.py
    ├── models/
    │   ├── config.py        # MockConfig factory
    │   └── scoring_types.py # Typed scored factories for trend models
    └── reports/             # Generated report output
        ├── dashboard.html   # Aggregated dashboard across all trends
        └── infrastructure/
            └── mock_ai_service/
                └── get_procedures/
                    ├── report.html   # Per-trend HTML report with charts
                    └── run_N.json    # Individual run results (run_0.json, run_1.json, …)
```

## Scoring Modes

Each field in the expected output can use a different scoring strategy:

| Mode         | Description                                                      | Use for                         |
| ------------ | ---------------------------------------------------------------- | ------------------------------- |
| `exact`      | Binary 1.0 or 0.0 — normalized string must match exactly         | Dates, ICD codes, enum types    |
| `partial`    | Token-level F1 score between expected and actual                 | Short text like provider names  |
| `semantic`   | Cosine similarity via sentence-transformers (`all-MiniLM-L6-v2`) | Descriptions, free-text fields  |
| `structural` | Jaccard similarity for lists/sets, key overlap for dicts         | Collections, nested structures  |
| `skip`       | Field is ignored during scoring                                  | Fields not relevant to the test |

If no mode is specified, one is inferred from the field type (`str` → partial,
`int`/`date` → exact, `list` → structural).

## Writing a Trend Test

A trend test subclasses `AIResultTest[T]` and defines:

1. **`test_id`** — unique identifier for this trend
2. **`mock_input`** — the input data to send to the AI service
3. **`get_expected()`** — returns ground truth (list of `Scored[T]` items with
   per-field scoring overrides)
4. **`get_actual(mock_input)`** — calls the AI service and returns the raw
   output

```python
from trendsetter.engine import AIResultTest, ScoredProcedure
from trendsetter.example_service.infrastructure.mock_ai_service import MockAiService
from trendsetter.example_service.infrastructure.mock_service_models import ProcedureResponseModel

class TestProceduresTrend(AIResultTest[ProcedureResponseModel]):
    test_id = "aws_procedures_trend"
    mock_input = [...]  # list of MedicalRecordPage

    async def get_expected(self):
        return [
            ScoredProcedure(
                ProcedureResponseModel(name="Rotator cuff repair", ...),
                name="exact",
                short_description="semantic",
                date_of_treatment="exact",
            ),
        ]

    async def get_actual(self, mock_input):
        ai_service = MockAiService(config=get_config())
        try:
            return await ai_service.get_procedures(mock_input)
        finally:
            await ai_service.close()
```

The `ScoredProcedure` wrapper provides IDE autocomplete for field names and
validates scoring mode types at edit time.

## Running a Trend

```bash
# Run all trend tests
pytest -v -s

# Run a specific trend test
pytest trends/infrastructure/mock_ai_service/get_procedures/test_get_procedures_trend.py -v -s
```

Each run automatically:

1. Calls the AI service with the mock input
2. Aligns actual items to expected items using best-match scoring
3. Scores every field according to its scoring mode
4. Saves `run_N.json` to `trends/reports/<trend_path>/`
5. Prints a colored CLI trend summary
6. Generates `report.html` in the same folder

## Viewing Reports

```bash
# List all trends with saved results
python -m trendsetter.engine.reports

# Show the latest run
python -m trendsetter.engine.reports aws_procedures_trend

# Show all runs side-by-side
python -m trendsetter.engine.reports aws_procedures_trend --all

# Show a specific run
python -m trendsetter.engine.reports aws_procedures_trend --run 2

# Show field-level trends across runs
python -m trendsetter.engine.reports aws_procedures_trend --trend

# Generate full HTML dashboard across all trends
python -m trendsetter.engine.reports dashboard

# Generate and open in browser
python -m trendsetter.engine.reports dashboard --open
```

## How Scoring Works

1. **Item alignment** — When expected is a list, the engine builds an NxM score
   matrix and greedily pairs each expected item with the highest-scoring actual
   item.
2. **Field scoring** — For each paired item, every field is scored using the
   assigned or inferred `ScoringMode`.
3. **Aggregation** — Field scores are averaged per item, item scores are
   averaged per run, producing an overall score between 0.0 and 1.0.
4. **Trend tracking** — Across runs, the engine computes per-field mean,
   standard deviation, min, max, and sparkline visualizations. Fields with std >
   0.15 are flagged as unstable.

## Screenshots

![Trend run output](.docs/image_01.png)

![Field-level scoring detail](.docs/image_02.png)

![HTML dashboard](.docs/image_03.png)
