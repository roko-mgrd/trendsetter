"""
Trend test: AWS AI Service → get_procedures

Calls the real AWS Bedrock AI service to extract procedures from sample pages,
then scores the result against a hand-verified expected output.

Run with:  pytest tests/trend/plcp_separator/infrastructure/aws_ai_service/get_procedures/get_procedures_trend.py -v -s
"""

import pytest


from trendsetter.engine import AIResultTest
from trendsetter.example_service.infrastructure.mock_ai_service import MockAiService
from trendsetter.example_service.infrastructure.mock_service_models import MedicalRecordPage, MockConfig, ProcedureResponseModel
from trendsetter.trends.models.config import get_config
from trendsetter.trends.models.scoring_types import ScoredProcedure


# ── Sample input ──────────────────────────────────────────────────────

SAMPLE_PAGE_TEXT = """
Patient Name: Maria Gonzalez
Date of Service: 2025-06-12
Provider: Dr. Robert Chen, MD
Facility: Southwest Orthopedic Center

OPERATIVE REPORT

Preoperative Diagnosis: Right shoulder rotator cuff tear
Postoperative Diagnosis: Right shoulder rotator cuff tear

Procedure Performed: Right shoulder arthroscopic rotator cuff repair

Anesthesia: General

Description of Procedure:
The patient was brought to the operating room and placed in the beach chair position.
After induction of general anesthesia, the right shoulder was prepped and draped in
the usual sterile fashion. A posterior portal was established, and the arthroscope was
introduced into the glenohumeral joint. Inspection revealed a full-thickness tear of
the supraspinatus tendon measuring approximately 2 cm. The torn edge was debrided,
and the greater tuberosity was prepared with a burr. Two suture anchors were placed,
and the tendon was repaired using a double-row technique. The joint was irrigated, and
the portals were closed with nylon sutures. The patient tolerated the procedure well
and was taken to recovery in stable condition.

PRIOR SURGICAL HISTORY:
- 2024-11-05: Right shoulder diagnostic arthroscopy and subacromial decompression
  performed by Dr. Chen at Southwest Orthopedic Center.
- 2023-08-20: Lumbar epidural steroid injection at L4-L5, performed by Dr. Williams
  at Pain Management Associates.
"""


# ── Expected output (ground truth) ───────────────────────────────────

EXPECTED = [
    ScoredProcedure(
        ProcedureResponseModel(
            name="Right shoulder arthroscopic rotator cuff repair",
            type="procedures__surgeries",
            short_description=(
                "Arthroscopic repair of a full-thickness supraspinatus tendon "
                "tear of the right shoulder using a double-row suture anchor technique."
            ),
            long_description=(
                "The patient was placed in the beach chair position under general "
                "anesthesia. A posterior portal was established and the arthroscope "
                "was introduced into the glenohumeral joint, revealing a full-thickness "
                "tear of the supraspinatus tendon measuring approximately 2 cm. The "
                "torn edge was debrided, the greater tuberosity prepared with a burr, "
                "and two suture anchors were placed. The tendon was repaired using a "
                "double-row technique. The joint was irrigated and portals closed with "
                "nylon sutures. The patient tolerated the procedure well."
            ),
            speciality="Orthopedics",
            provider="Dr. Robert Chen",
            facility="Southwest Orthopedic Center",
            date_of_treatment="2025-06-12",
        ),
        short_description="semantic",
        long_description="semantic",
        type="exact",
        speciality="exact",
        date_of_treatment="exact",
        provider="semantic",
        name="exact"
    ),
    ScoredProcedure(
        ProcedureResponseModel(
            name="Right shoulder diagnostic arthroscopy and subacromial decompression",
            type="procedures__surgeries",
            short_description=(
                "Diagnostic arthroscopy of the right shoulder with subacromial "
                "decompression."
            ),
            long_description=None,
            speciality="Orthopedics",
            provider="Dr. Chen",
            facility="Southwest Orthopedic Center",
            date_of_treatment="2024-11-05",
        ),
        short_description="semantic",
        long_description="semantic",
        type="exact",
        speciality="exact",
        date_of_treatment="exact",
        provider="semantic"
    ),
    ScoredProcedure(
        ProcedureResponseModel(
            name="Lumbar epidural steroid injection at L4-L5",
            type="procedures__injections",
            short_description=(
                "Epidural steroid injection at the L4-L5 level of the lumbar spine."
            ),
            long_description="Lumbar epidural steroid injection administered at the L4-L5 level for pain managment.",
            speciality="Anesthesiology",
            provider="Dr. Williams",
            facility="Pain Management Associates",
            date_of_treatment="2023-08-20",
        ),
        short_description="semantic",
        long_description="semantic",
        type="exact",
        speciality="exact",
        date_of_treatment="exact",
        provider="semantic"
    ),
]


# ── Test class ────────────────────────────────────────────────────────

class TestProceduresTrend(AIResultTest[ProcedureResponseModel]):
    test_id = "aws_procedures_trend"
    mock_input = [
        MedicalRecordPage(
            page_number=1,
            page_sections=["clinical__visit"],
            page_date="2025-06-12",
            patient_name="Maria Gonzalez",
            healthcare_provider="Dr. Robert Chen",
            healthcare_facility="Southwest Orthopedic Center",
            short_summary="Operative report for right shoulder arthroscopic rotator cuff repair",
            summary="Operative report for right shoulder arthroscopic rotator cuff repair with prior surgical history.",
            text=SAMPLE_PAGE_TEXT,
        ),
    ]

    async def get_expected(self):
        return EXPECTED

    async def get_actual(self, mock_input):
        config: MockConfig = get_config()

        ai_service = MockAiService(config=config)
        try:
            result = await ai_service.get_procedures(mock_input)
            return result
        finally:
            await ai_service.close()


@pytest.mark.asyncio
async def test_procedures_trend():
    t = TestProceduresTrend()
    await t.run_scores()
