"""
Trend test: AWS AI Service → get_patient_info (single object with nested model + list)

Calls the real AWS Bedrock AI service to extract patient information from sample pages,
then scores the result against a hand-verified expected output.

Run with:  pytest trends/infrastructure/mock_ai_service/get_patient_info/test_get_patient_info_trend.py -v -s
"""

import pytest

from trendsetter.engine import AIResultTest
from trendsetter.example_service.infrastructure.mock_ai_service import MockAiService
from trendsetter.example_service.infrastructure.mock_service_models import (
    MedicalRecordPage,
    MockConfig,
    PatientInfoResponseModel,
    PatientAddressModel,
    DiagnosticModel,
)
from trendsetter.trends.models.config import get_config
from trendsetter.trends.models.scoring_types import ScoredPatientInfo, ScoredPatientAddress, ScoredDiagnostic


# ── Sample input ──────────────────────────────────────────────────────

SAMPLE_PAGE_TEXT = """
Patient Name: Maria Gonzalez
Date of Birth: 1978-03-22
Age: 47
Address: 1420 Mesa Drive, Tucson, United States

CLINICAL VISIT — 2025-06-12
Provider: Dr. Robert Chen, MD
Facility: Southwest Orthopedic Center

ASSESSMENT:

1. Right shoulder rotator cuff tear — full-thickness, confirmed on MRI dated 2025-05-28.
   ICD-10: M75.110

2. Lumbar radiculopathy — chronic, L4-L5 level. Documented since 2023-08-10.
   ICD-10: M54.17

3. Essential hypertension — controlled on current medication regimen. Diagnosed 2020-03-15.
   ICD-10: I10

PLAN:
Proceed with right shoulder arthroscopic rotator cuff repair.
Continue current hypertension management with Lisinopril.
"""


# ── Expected output (ground truth) — single object ───────────────────

SCORED_DIAGNOSTICS = [
    ScoredDiagnostic(
        DiagnosticModel(
            name="Right shoulder rotator cuff tear",
            icd_code="M75.110",
            date_of_diagnosis="2025-05-28",
        ),
        name="semantic",
        icd_code="exact",
        date_of_diagnosis="exact",
    ),
    ScoredDiagnostic(
        DiagnosticModel(
            name="Lumbar radiculopathy",
            icd_code="M54.17",
            date_of_diagnosis="2023-08-10",
        ),
        name="semantic",
        icd_code="exact",
        date_of_diagnosis="exact",
    ),
    ScoredDiagnostic(
        DiagnosticModel(
            name="Essential hypertension",
            icd_code="I10",
            date_of_diagnosis="2020-03-15",
        ),
        name="semantic",
        icd_code="exact",
        date_of_diagnosis="exact",
    ),
]

EXPECTED = ScoredPatientInfo(
    PatientInfoResponseModel(
        name="Maria Gonzalez",
        age=47,
        address=PatientAddressModel(
            street="1420 Mesa Drive",
            city="Tucson",
            country="United States",
        ),
        diagnostics=[d.item for d in SCORED_DIAGNOSTICS],
    ),
    name="exact",
    age="exact",
    address=ScoredPatientAddress(
        PatientAddressModel(
            street="1420 Mesa Drive",
            city="Tucson",
            country="United States",
        ),
        street="exact",
        city="exact",
        country="exact",
    ),
)
EXPECTED.item.diagnostics = SCORED_DIAGNOSTICS  # type: ignore


# ── Test class ────────────────────────────────────────────────────────

class TestPatientInfoTrend(AIResultTest[PatientInfoResponseModel]):
    test_id = "aws_patient_info_trend"
    mock_input = [
        MedicalRecordPage(
            page_number=1,
            page_sections=["clinical__visit"],
            page_date="2025-06-12",
            patient_name="Maria Gonzalez",
            healthcare_provider="Dr. Robert Chen",
            healthcare_facility="Southwest Orthopedic Center",
            short_summary="Clinical visit with assessment of rotator cuff tear, radiculopathy, and hypertension",
            summary="Clinical visit documenting patient demographics, address, and three active diagnoses.",
            text=SAMPLE_PAGE_TEXT,
        ),
    ]

    async def get_expected(self):
        return EXPECTED

    async def get_actual(self, mock_input):
        config: MockConfig = get_config()

        ai_service = MockAiService(config=config)
        try:
            return await ai_service.get_patient_info(mock_input)
        finally:
            await ai_service.close()


@pytest.mark.asyncio
async def test_patient_info_trend():
    t = TestPatientInfoTrend()
    await t.run_scores()
