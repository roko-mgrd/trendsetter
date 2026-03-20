import datetime
from typing import Generic, List, Optional, TypeVar

from pydantic import BaseModel, Field, field_validator

T = TypeVar("T", bound=BaseModel)


def parse_iso_date(date_string: str) -> str | None:
    """
    Parse a date string trying multiple formats and return in YYYY-MM-DD format.

    Formats tried in order:
    1. YYYY-MM-DD (ISO format)
    2. YYYY/MM/DD
    3. MM-DD-YYYY
    4. MM/DD/YYYY
    5. DD MMM YYYY
    6. DD/MM/YY

    Args:
        date_string: The date string to parse

    Returns:
        A string in YYYY-MM-DD format if parsing succeeds, None otherwise
    """
    if not date_string:
        return None

    formats = [
        "%Y-%m-%d",  # YYYY-MM-DD
        "%Y/%m/%d",  # YYYY/MM/DD
        "%m-%d-%Y",  # MM-DD-YYYY
        "%m/%d/%Y",  # MM/DD/YYYY
        "%d %b %Y",  # DD MMM YYYY - 08 Feb 2025
        "%d/%m/%y",  # DD/MM/YY - 02/08/25
    ]

    for fmt in formats:
        try:
            parsed = datetime.datetime.strptime(date_string.strip(), fmt)
            return parsed.strftime("%Y-%m-%d")
        except ValueError:
            continue

    return None


class MockConfig(BaseModel):

    aws_region: str
    aws_bedrock_bearer_token: str
    aws_bedrock_model_id: str
    llm_temperature: float


class MedicalRecordPage(BaseModel):
    page_number: int
    page_sections: List[str]
    page_date: Optional[str]
    patient_name: Optional[str]
    healthcare_provider: Optional[str]
    healthcare_facility: Optional[str]
    short_summary: Optional[str]
    summary: Optional[str]
    text: str


class ListResponseModel(BaseModel, Generic[T]):
    """Generic list response model for AI responses."""
    items: List[T] = Field(default_factory=list)


class ProcedureResponseModel(BaseModel):
    name: Optional[str] = Field(
        default=None, description="""
The official or commonly used name of the procedure.
""")
    short_description: Optional[str] = Field(
        default=None, description="A brief summary explaining what the procedure is or why it was performed")
    long_description: Optional[str] = Field(
        default=None,
        description="A more detailed explanation of the procedure, including findings, method, or purpose if described in the text.")
    type: Optional[str] = Field(default=None, description="""
Type of the procedure. Must be one of:
  - 'procedures__surgeries': Any major operative intervention requiring general, regional or local anesthesia, inpatient or outpatient care, or extensive wound repair.
  - 'procedures__injections': Therapeutic injections delivered to manage pain or inflammation (e.g., epidurals, nerve blocks, joint injections).
  - 'procedures__other': All other performed interventional treatments that are **not** surgeries or injections, such as catheterizations, implantations (e.g., spinal cord stimulator placement), wound debridement, nerve ablations, endoscopic interventions, minimally invasive procedures without anesthesia, durable medical equipment placements, or any therapeutic procedure that does not fit the surgery/injection definitions.
Choose the option that best matches the documented intervention; leave null if the text does not specify which category applies.""")
    speciality: Optional[str] = Field(default=None, description=f"""
The medical specialty most relevant to the procedure.
""")
    provider: Optional[str] = Field(
        default=None,
        description=f"""
Name of the clinician, physician or provider who performed or ordered the procedure, if stated.
""")
    facility: Optional[str] = Field(
        default=None, description=f"""
Name of the hospital, clinic, or facility where the procedure occurred, if mentioned.
""")
    date_of_treatment: Optional[str] = Field(
        default=None,
        description=f"""
Date on which the procedure was performed.

    - extract only when procedure date is mentioned
""")

    @field_validator("date_of_treatment", mode="before")
    def validate_date(cls, v):
        return parse_iso_date(v)


class MedicationResponseModel(BaseModel):
    name: Optional[str] = Field(
        default=None, description="The name of the medication as documented (brand or generic).")
    dosage: Optional[str] = Field(
        default=None, description="The prescribed dosage, e.g. '500 mg', '10 mg/mL'.")
    frequency: Optional[str] = Field(
        default=None, description="How often the medication is taken, e.g. 'twice daily', 'every 8 hours', 'PRN'.")
    route: Optional[str] = Field(
        default=None, description="Route of administration, e.g. 'oral', 'topical', 'intravenous', 'intramuscular'.")
    prescribing_provider: Optional[str] = Field(
        default=None, description="Name of the clinician who prescribed or ordered the medication, if stated.")
    date_prescribed: Optional[str] = Field(
        default=None, description="Date on which the medication was prescribed or started.")
    reason: Optional[str] = Field(
        default=None, description="The indication or reason the medication was prescribed, if mentioned.")

    @field_validator("date_prescribed", mode="before")
    def validate_date(cls, v):
        return parse_iso_date(v)


class PatientAddressModel(BaseModel):
    street: Optional[str] = Field(
        default=None, description="Street address of the patient.")
    city: Optional[str] = Field(
        default=None, description="City of the patient's address.")
    country: Optional[str] = Field(
        default=None, description="Country of the patient's address.")


class DiagnosticModel(BaseModel):
    name: Optional[str] = Field(
        default=None, description="Name or description of the diagnosis.")
    icd_code: Optional[str] = Field(
        default=None, description="ICD-10 code for the diagnosis, if available.")
    date_of_diagnosis: Optional[str] = Field(
        default=None, description="Date the diagnosis was made or documented.")

    @field_validator("date_of_diagnosis", mode="before")
    def validate_date(cls, v):
        return parse_iso_date(v)


class PatientInfoResponseModel(BaseModel):
    name: Optional[str] = Field(
        default=None, description="Full name of the patient.")
    age: Optional[int] = Field(
        default=None, description="Age of the patient in years.")
    address: Optional[PatientAddressModel] = Field(
        default=None, description="Patient's home address.")
    diagnostics: List[DiagnosticModel] = Field(
        default_factory=list, description="List of diagnoses associated with the patient.")
