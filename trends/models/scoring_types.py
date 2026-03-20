"""
Typed Scored factories — one per model — for IDE autocomplete + static type
checking on field-level scoring overrides.

Usage:
    from tests.trend.engine import ScoredProcedure

    ScoredProcedure(
        ProcedureResponseModel(...),
        type="exact",          # ← autocomplete + type-checked
        speciality="exact",
    )
"""

from __future__ import annotations

from typing import TYPE_CHECKING, TypedDict, Unpack

from trendsetter.engine.fields import ScoringMode
from trendsetter.engine.scored import Scored
from trendsetter.example_service.infrastructure.mock_service_models import ProcedureResponseModel, MedicationResponseModel, PatientInfoResponseModel, PatientAddressModel, DiagnosticModel


# ── ProcedureResponseModel ────────────────────────────────────────────

class ProcedureScoring(TypedDict, total=False):
    name: ScoringMode
    short_description: ScoringMode
    long_description: ScoringMode
    type: ScoringMode
    speciality: ScoringMode
    provider: ScoringMode
    facility: ScoringMode
    date_of_treatment: ScoringMode


def ScoredProcedure(
    item: ProcedureResponseModel,
    **modes: Unpack[ProcedureScoring],
) -> Scored[ProcedureResponseModel]:
    return Scored(item, **modes)


# ── MedicationResponseModel ──────────────────────────────────────────

class MedicationScoring(TypedDict, total=False):
    name: ScoringMode
    dosage: ScoringMode
    frequency: ScoringMode
    route: ScoringMode
    prescribing_provider: ScoringMode
    date_prescribed: ScoringMode
    reason: ScoringMode


def ScoredMedication(
    item: MedicationResponseModel,
    **modes: Unpack[MedicationScoring],
) -> Scored[MedicationResponseModel]:
    return Scored(item, **modes)


# ── PatientAddressModel ───────────────────────────────────────────────

class PatientAddressScoring(TypedDict, total=False):
    street: ScoringMode
    city: ScoringMode
    country: ScoringMode


def ScoredPatientAddress(
    item: PatientAddressModel,
    **modes: Unpack[PatientAddressScoring],
) -> Scored[PatientAddressModel]:
    return Scored(item, **modes)


# ── DiagnosticModel ───────────────────────────────────────────────────

class DiagnosticScoring(TypedDict, total=False):
    name: ScoringMode
    icd_code: ScoringMode
    date_of_diagnosis: ScoringMode


def ScoredDiagnostic(
    item: DiagnosticModel,
    **modes: Unpack[DiagnosticScoring],
) -> Scored[DiagnosticModel]:
    return Scored(item, **modes)


# ── PatientInfoResponseModel ─────────────────────────────────────────

class PatientInfoScoring(TypedDict, total=False):
    name: ScoringMode
    age: ScoringMode
    address: ScoringMode | Scored[PatientAddressModel]
    diagnostics: ScoringMode


def ScoredPatientInfo(
    item: PatientInfoResponseModel,
    **modes: Unpack[PatientInfoScoring],
) -> Scored[PatientInfoResponseModel]:
    return Scored(item, **modes)
