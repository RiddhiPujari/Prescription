from __future__ import annotations

from enum import Enum
from typing import Any
from pydantic import BaseModel, Field

class Assertion(str, Enum):
    AFFIRMED = "affirmed"
    DENIED = "denied"
    UNCERTAIN = "uncertain"
    BASELINE = "baseline_or_historical"
    QUESTIONED = "questioned_only"
    PLANNED = "planned"

class Severity(str, Enum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"

class Evidence(BaseModel):
    turn_id: int
    line_number: int
    speaker: str
    speaker_role: str
    text: str

class TranscriptTurn(BaseModel):
    turn_id: int
    line_number: int
    speaker: str
    speaker_role: str
    text: str

class ClinicalItem(BaseModel):
    value: str
    assertion: Assertion = Assertion.AFFIRMED
    category: str = "clinical_item"
    confidence: float = 0.0
    extraction_method: str = "rules"
    duration: str | None = None
    notes: str | None = None
    evidence: list[Evidence] = Field(default_factory=list)
    details: dict[str, Any] = Field(default_factory=dict)

class Medication(ClinicalItem):
    context: str = "mentioned"  # current_medication | new_prescription | conditional_recommendation | stopped_medication
    verification: str = "formulary_verified"
    dosage: str | None = None
    frequency: str | None = None
    duration_of_use: str | None = None

class RejectedCandidate(BaseModel):
    value: str
    source: str = "model_or_rule_candidate"
    reason: str
    evidence: list[Evidence] = Field(default_factory=list)

class QualityFlag(BaseModel):
    code: str
    severity: Severity
    message: str
    field: str | None = None
    related_values: list[str] = Field(default_factory=list)
    evidence: list[Evidence] = Field(default_factory=list)

class ClinicalRecord(BaseModel):
    source_file: str
    extraction_mode: str = "hybrid_candidate_model_plus_context_and_formulary_rules_no_generative_inference"
    model_name: str | None = None
    model_enabled: bool = False
    model_loaded: bool = False

    transcript_turns: list[TranscriptTurn] = Field(default_factory=list)
    chief_complaints: list[ClinicalItem] = Field(default_factory=list)
    active_symptoms: list[ClinicalItem] = Field(default_factory=list)
    uncertain_symptoms: list[ClinicalItem] = Field(default_factory=list)
    denied_symptoms: list[ClinicalItem] = Field(default_factory=list)
    baseline_symptoms: list[ClinicalItem] = Field(default_factory=list)
    past_medical_history: list[ClinicalItem] = Field(default_factory=list)
    allergies: list[ClinicalItem] = Field(default_factory=list)
    allergy_status: str = "not_mentioned"

    current_medications: list[Medication] = Field(default_factory=list)
    prescribed_medications: list[Medication] = Field(default_factory=list)
    conditional_medication_recommendations: list[Medication] = Field(default_factory=list)
    stopped_medications: list[Medication] = Field(default_factory=list)
    treatment_classes: list[ClinicalItem] = Field(default_factory=list)

    clinical_findings: list[ClinicalItem] = Field(default_factory=list)
    investigations_advised: list[ClinicalItem] = Field(default_factory=list)
    provisional_diagnosis: list[ClinicalItem] = Field(default_factory=list)
    differential_considerations: list[ClinicalItem] = Field(default_factory=list)
    lifestyle_advice: list[ClinicalItem] = Field(default_factory=list)
    follow_up_instructions: list[ClinicalItem] = Field(default_factory=list)

    rejected_candidates: list[RejectedCandidate] = Field(default_factory=list)
    unresolved_prescription_sentences: list[ClinicalItem] = Field(default_factory=list)
    limitations: list[str] = Field(default_factory=list)
