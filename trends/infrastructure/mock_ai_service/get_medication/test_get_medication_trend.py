"""
Trend test: AWS AI Service → get_medication (single object)

Calls the real AWS Bedrock AI service to extract a single medication from a
simple prescription note, then scores the result against hand-verified ground truth.

Run with:  pytest trends/infrastructure/mock_ai_service/get_medications/test_get_medications_trend.py -v -s
"""

import pytest

from trendsetter.engine import AIResultTest
from trendsetter.example_service.infrastructure.mock_ai_service import MockAiService
from trendsetter.example_service.infrastructure.mock_service_models import MedicalRecordPage, MockConfig, MedicationResponseModel
from trendsetter.trends.models.config import get_config
from trendsetter.trends.models.scoring_types import ScoredMedication


# ── Sample input ──────────────────────────────────────────────────────

SAMPLE_PAGE_TEXT = """
Patient Name: James Patterson
Date of Visit: 2025-09-15
Provider: Dr. Lisa Ramirez, MD
Facility: Central Spine Institute

PRESCRIPTION

Medication: Gabapentin 300 mg capsules
Sig: Take 1 capsule by mouth three times daily for neuropathic pain
Quantity: 90 capsules
Refills: 2
Start date: 2025-09-15

Assessment: Patient presents with chronic radiculopathy following lumbar
decompression surgery. Gabapentin initiated for neuropathic pain management.
"""


# ── Expected output (ground truth) — single object ───────────────────

EXPECTED = ScoredMedication(
    MedicationResponseModel(
        name="Gabapentin",
        dosage="300 mg",
        frequency="three times daily",
        route="oral",
        prescribing_provider="Dr. Lisa Ramirez",
        date_prescribed="2025-09-15",
        reason="neuropathic pain",
    ),
    name="exact",
    dosage="exact",
    frequency="semantic",
    route="exact",
    prescribing_provider="semantic",
    date_prescribed="exact",
    reason="semantic",
)


# ── Test class ────────────────────────────────────────────────────────

class TestMedicationTrend(AIResultTest[MedicationResponseModel]):
    test_id = "aws_medications_trend"
    mock_input = [
        MedicalRecordPage(
            page_number=1,
            page_sections=["clinical__visit"],
            page_date="2025-09-15",
            patient_name="James Patterson",
            healthcare_provider="Dr. Lisa Ramirez",
            healthcare_facility="Central Spine Institute",
            short_summary="Prescription for Gabapentin for neuropathic pain",
            summary="Single prescription for Gabapentin 300 mg for neuropathic pain following lumbar decompression.",
            text=SAMPLE_PAGE_TEXT,
        ),
    ]

    async def get_expected(self):
        return EXPECTED

    async def get_actual(self, mock_input):
        config: MockConfig = get_config()

        ai_service = MockAiService(config=config)
        try:
            return await ai_service.get_medication(mock_input)
        finally:
            await ai_service.close()


@pytest.mark.asyncio
async def test_medication_trend():
    t = TestMedicationTrend()
    await t.run_scores()
