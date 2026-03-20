from typing import List

from trendsetter.example_service.infrastructure.base_ai_service import BaseAiService
from trendsetter.example_service.infrastructure.mock_service_models import MockConfig, MedicalRecordPage, ListResponseModel, ProcedureResponseModel, MedicationResponseModel, PatientInfoResponseModel


class MockAiService(BaseAiService):

    def __init__(self, config: MockConfig):
        super().__init__(config=config)

    def get_medical_records(self, pages: List[MedicalRecordPage]) -> str:
        page_text = "".join(
            [f"""
## PAGE {p.page_number or i + 1} ##
{p.text}"
"""
                for i, p in enumerate(pages)
            ]
        )
        return f"""
You are a medical document analysis assistant. 

Your input is text of medical record pages placed inside <medical_record> tag.

<medical_record>
{page_text}
</medical_record>
"""

    async def get_procedures(self, pages: List[MedicalRecordPage]):

        medical_records_text = self.get_medical_records(pages)
        procedures_prompt = """
# DEFINITION — WHAT IS A PROCEDURE?

A procedure is a specific medical or surgical intervention that was **actually performed** on the patient. The defining factor is that a **physical intervention was carried out on the patient's body** — not just an evaluation, not just a test, not just a visit. Something was **done to** the patient, not just **assessed about** the patient.

**Rule: One operative note equals one procedure entry.**

- If a single operative note describes multiple procedures performed during one surgical session (e.g., an operative note documenting discectomy, fusion, and instrumentation all performed together), that is one procedure entry. The entry should capture all procedures described within that single operative note.
- If multiple separate operative notes exist for the same date documenting consecutive but distinct surgical sessions (e.g., one operative note from an orthopedic surgeon followed by a separate operative note from a neurosurgeon, both on the same day), each operative note is its own procedure entry. Two operative notes on the same day equals two procedure entries.

Examples

- One operative note dated 03/15/2024 describes anterior cervical discectomy and fusion with plating at C5-C6 → One procedure entry capturing everything in that operative note.
-Two separate operative notes dated 03/15/2024 — one from Dr. Smith documenting a lumbar decompression, another from Dr. Jones documenting hardware placement immediately after → Two procedure entries, one per operative note, noting they occurred consecutively on the same date.

**Rule: How to identify separate operative notes vs. one operative note.**

- Different document headers or report numbers → Separate operative notes → Separate entries
- Different performing surgeons → Separate operative notes → Separate entries
- Different dictation or signature timestamps → Separate operative notes → Separate entries
- One continuous document describing multiple steps by the same surgeon in the same session → One operative note → One entry

Merge near-identical entries only when the same procedure at the same site appears on multiple pages or in multiple sections of the record (e.g., referenced in a discharge summary and also in the operative note). That is one procedure documented in two places, not two procedures. Retain the most clinically detailed version, which is typically the operative note itself.
Treat procedures as distinct entries if they differ by: operative note, performing surgeon, anatomical site (cervical vs. lumbar), laterality (left vs. right), technique or approach (interlaminar vs. transforaminal), or date.

**Rule: For In-office procedures**
Apply the same operative note counting logic adapted for visit notes. If one visit note documents multiple injections performed during the same encounter (e.g., "trigger point injections to bilateral trapezius, bilateral levator scapulae, and bilateral rhomboids"), that is one procedure entry capturing all injections documented in that single visit note.
If the visit note documents two distinctly different types of procedures during the same visit (e.g., "performed right knee corticosteroid injection and removed sutures from left forearm"), those are two procedure entries because they are different interventions to different sites for different purposes.

## EVIDENCE OF COMPLETION — Required to Extract

A procedure should **only** be extracted if there is direct evidence it was performed:

1. **Operative report or procedure note** — Contains documented findings, technique description, instruments used, and post-procedure disposition
2. **Anesthesia record** — Documents anesthesia administered for a specific procedure
3. **Post-procedure orders or recovery notes** — Documents immediate post-procedure care
4. **Discharge summary stating procedure was performed** — "Patient underwent C5-C6 arthroplasty on [date]"

## TYPES OF PROCEDURES

- Surgical - eg. Arthroscopic knee repair, lumbar discectomy, spinal fusion, rotator cuff repair, carpal tunnel release, ACL reconstruction, cervical disc arthroplasty |
- Injection-based - eg. Epidural steroid injection (cervical, lumbar), facet joint injection, trigger point injection, nerve block, sacroiliac joint injection, therapeutic knee injection (hyaluronic acid, corticosteroid), Botox injection
- Interventional/minimally invasive - eg. Radiofrequency ablation (RFA), spinal cord stimulator trial/implant, intrathecal pump implant, catheterization
- Emergency/resuscitative - eg. Intubation, chest tube placement, central line placement, defibrillation, emergency surgery
- Wound care - Debridement, wound vac placement, skin grafting, suturing of lacerations, staple placement/removal
- Manipulation under anesthesia (MUA) - Joint manipulation performed while patient is sedated |
- Same-day hospital procedures - Any procedure performed in hospital where patient was discharged same day

## WHERE TO FIND PROCEDURES

- Operative reports — "Operative Report," "Operative Note," "Surgical Report," "OR Report," "Brief Operative Note"
- Procedure notes — "Procedure Note," "Procedure Report," "Injection Note," "Interventional Procedure Report"
- Anesthesia records — "Anesthesia Record," "Anesthesia Report" — confirms a procedure took place and documents anesthesia type

## EXTRACT

- Each medical or surgical intervention actually performed on the patient. Evidence of completion is required — operative reports, procedure notes
- Epidural steroid injections (cervical, lumbar)
- Facet injections, joint injections, arthroscopy, catheterizations
- Surgeries, excisions, operative repairs, or implantation
- Airway management, venous access, or anesthesia procedures
- Items from past medical history, reviewed surgical, and procedure History should be included.

## DO NOT EXTRACT AS PROCEDURES

- Scheduled, planned, or recommended procedures not yet performed — "recommend surgical consultation" or "patient scheduled for MRI-guided injection next month" is not a completed procedure
- Referrals and orders for a surgery – indicate scheduling for a procedure but are not procedures themselves
- Consent forms without evidence of completion
- Imaging
- Radiographs
- Diagnostic studies — MRI, CT, X-ray, EMG, etc.
- Contrast injections performed solely for diagnostic imaging (arthrogram, myelogram contrast administration, CT-guided biopsy needle placement for imaging purposes). These are preparation for diagnostic studies, not therapeutic interventions
- Physical exam maneuvers — Spurling's test, straight leg raise, McMurray's test, Tinel's sign. These are diagnostic assessment techniques, not interventions performed on the patient.
- Medication prescribed — writing a prescription at a visit is not a procedure. The prescription goes under Medications.
- Chiropractic adjustments
- Preparation activities
- Acupuncture
- Arthrograms
- Pre-procedure diagnostics that informed the decision to operate (e.g., MRI showing tear → arthroscopic repair)
- Post-procedure diagnostics (e.g., post-surgical X-ray confirming hardware placement)
- Recommendation for a future procedure — "recommend ESI" or "discussed surgical options" is a clinical visit discussion, not a procedure.
- Vital signs or point-of-care testing — blood pressure check, in-office glucose test, pulse oximetry. -These are clinical observations or diagnostics, not procedures.
- Patient education or instruction — demonstrating exercises, providing home care instructions  

Analyze all pages together as one document and extract all **completed medical procedures**.

"""

        messages = [
            {
                "role": "user",
                "content": [
                    {
                        "text": medical_records_text,
                    },
                    {
                        "cachePoint": {"type": "default"},
                    },
                    {
                        "text": procedures_prompt,
                    },
                ],
            },
        ]

        response = await self._process(
            messages=messages,
        )
        print(
            f"\n[get_procedures] _process response type={type(response).__name__}, length={len(response) if response else 'None'}")

        if response is None:
            return []

        parsed = await self._parse(
            response, ListResponseModel[ProcedureResponseModel],
        )
        print(f"[get_procedures] parsed={parsed}")
        print(f"[get_procedures] returning {len(parsed.items)} items")

        return parsed.items

    async def get_medication(self, pages: List[MedicalRecordPage]) -> MedicationResponseModel:

        medical_records_text = self.get_medical_records(pages)
        medications_prompt = """
You are a medical document analysis assistant.

Analyze the provided medical record and extract the **single primary medication** being prescribed or administered.

Return exactly one medication — the main medication that is the focus of this document.
Do not return a list. Return a single medication object with its name, dosage, frequency, route, prescribing provider, date prescribed, and reason.
"""

        messages = [
            {
                "role": "user",
                "content": [
                    {
                        "text": medical_records_text,
                    },
                    {
                        "cachePoint": {"type": "default"},
                    },
                    {
                        "text": medications_prompt,
                    },
                ],
            },
        ]

        response = await self._process(
            messages=messages,
        )
        print(
            f"\n[get_medication] _process response type={type(response).__name__}, length={len(response) if response else 'None'}")

        if response is None:
            return MedicationResponseModel()

        parsed = await self._parse(
            response, MedicationResponseModel,
        )
        print(f"[get_medication] parsed={parsed}")

        return parsed

    async def get_patient_info(self, pages: List[MedicalRecordPage]) -> PatientInfoResponseModel:

        medical_records_text = self.get_medical_records(pages)
        patient_info_prompt = """
You are a medical document analysis assistant.

Analyze the provided medical record and extract the **patient information**.

Return a single object with:
- name: the patient's full name
- age: the patient's age in years (as an integer)
- address: an object with street, city, and country
- diagnostics: a list of diagnoses, each with name, icd_code (if available), and date_of_diagnosis (if available)

Extract only information explicitly stated in the document. Leave fields null if not mentioned.
"""

        messages = [
            {
                "role": "user",
                "content": [
                    {
                        "text": medical_records_text,
                    },
                    {
                        "cachePoint": {"type": "default"},
                    },
                    {
                        "text": patient_info_prompt,
                    },
                ],
            },
        ]

        response = await self._process(
            messages=messages,
        )
        print(
            f"\n[get_patient_info] _process response type={type(response).__name__}, length={len(response) if response else 'None'}")

        if response is None:
            return PatientInfoResponseModel()

        parsed = await self._parse(
            response, PatientInfoResponseModel,
        )
        print(f"[get_patient_info] parsed={parsed}")

        return parsed
