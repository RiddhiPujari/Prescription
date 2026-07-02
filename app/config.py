from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MODEL_NAME = "d4data/biomedical-ner-all"
DEFAULT_MODEL_THRESHOLD = 0.62

DOCTOR_ALIASES = {"dr", "doctor", "physician", "clinician", "gp"}
PATIENT_ALIASES = {"p", "pt", "patient", "caller", "client"}

PRESCRIPTION_CUES = (
    "start", "take", "prescribe", "prescribed", "continue", "give", "administer",
)
CONDITIONAL_MEDICATION_CUES = (
    "can use", "may use", "could use", "if needed", "as needed", "for pain such as",
    "you can take", "you may take", "can take",
)
CURRENT_MEDICATION_CUES = (
    "i take", "i am taking", "i'm taking", "i use", "i am on", "i'm on",
)
STOPPED_MEDICATION_CUES = (
    "used to take", "stopped", "no longer take", "quit taking", "came off",
)

PLAN_CUES = ("will do", "we will do", "arrange", "order", "recommend", "get a", "do a", "do an", "schedule")
INVESTIGATION_PATTERNS = {
    "Chest X-ray": (r"\bchest\s*x\s*-?\s*ray\b",),
    "X-ray": (r"\bx\s*-?\s*ray\b",),
    "COVID swab": (r"\bcovid\s*(?:19\s*)?(?:swab|test)\b",),
    "Blood test": (r"\bblood\s*(?:test|work|tests)\b",),
    "Urine test": (r"\burine\s*(?:test|analysis)\b",),
    "ECG": (r"\b(?:ecg|ekg)\b",),
    "MRI": (r"\bmri\b",),
    "Ultrasound": (r"\bultrasound\b",),
}

FOLLOW_UP_CUES = ("follow up", "follow-up", "return", "reassess", "come back", "go to hospital", "go to the emergency", "results are available", "results should come")
LIFESTYLE_CUES = ("self-isolate", "isolate", "stay away from", "rest", "drink fluids", "hydrate", "avoid")
FINDING_CUES = ("on examination", "exam shows", "examination shows", "temperature is", "blood pressure is", "oxygen saturation", "x-ray shows", "swab positive", "swab negative", "wheezing heard")

FRAGMENT_MIN_CHARS = 4
