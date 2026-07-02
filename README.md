# Clinical Consultation Extractor v4

A modular, safety-first project that turns a **speaker-labelled Doctor/Patient transcript** into:

- `structured_clinical_data.json` - traceable clinical data
- `validation_report.json` - missing, inconsistent, and uncertain information
- `rejected_candidates.json` - internal audit trail; never copied into the clinician-facing report
- `consultation_summary.docx` - human-readable documentation draft
- optionally, `ollama_candidate_review.json` - local LLM review candidate, **not merged automatically**

> **Safety boundary:** This project documents only what is stated in a transcript. It does not diagnose, prescribe, complete a missing dose, or create a missing follow-up instruction. Every final item has evidence: speaker, line number, and source quote.

## Workflow

```text
Speaker-labelled transcript
        |
        v
1. Normalise speakers: Dr/Doctor/Physician -> DOCTOR; P/Pt/Patient -> PATIENT
        |
        v
2. Split turns and sentences; connect Doctor questions with the following Patient reply
        |
        v
3. Detect rule-based clinical concepts + optional biomedical NER candidates
        |
        v
4. Rebuild/validate medication candidates against exact original text + local formulary
        |
        v
5. Classify context: current medicine / new prescription / conditional recommendation / drug class / stopped medicine
        |
        v
6. Validate: fragments, missing prescription details, source mismatch, question-only symptoms, conflicts, etc.
        |
        v
JSON + DOCX documentation draft
```

## Why v4 is safer than raw NER output

A biomedical NER model can mark fragments such as `anti`, `infl`, `ories`. In v4, model output is only a **candidate finder**.

A medication reaches the DOCX only if it:

1. is a complete phrase in the original transcript;
2. matches a medicine/brand alias in `data/medicines.csv`;
3. appears in the exact source quote;
4. has a known context from Doctor/Patient dialogue;
5. is not a token fragment, a drug class, disease, or ordinary English text.

For example:

```text
Dr: You can use anti-inflammatories for pain, such as ibuprofen.
```

is documented as:

- **Conditional medication recommendation:** Ibuprofen
- **Treatment class/advice:** Anti-inflammatory medication

It is **not** documented as a complete prescription because dose, frequency, and duration were not spoken.

## Speaker aliases

```text
DOCTOR: Dr, Dr., Doctor, Physician, Clinician, GP
PATIENT: P, P., Pt, Pt., Patient, Caller, Client
```

## Installation

Extract to a short path, for example `C:\cex4`, then in VS Code Git Bash:

```bash
cd /c/cex4
python -m venv .venv
source .venv/Scripts/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## Run

Quick rules/formulary test:

```bash
python main.py --file input_transcripts/sample_medication_contexts.txt --no-model
```

Rules + optional biomedical NER model:

```bash
python main.py --file input_transcripts/sample_medication_contexts.txt
```

Run a real transcript:

```bash
python main.py --file input_transcripts/your_transcript.txt
```

Use cached model files only:

```bash
python main.py --file input_transcripts/your_transcript.txt --offline
```

## Optional Ollama review

Ollama is optional. It is **not required** for the normal project and is not trusted automatically.

1. Install Ollama separately.
2. Download a local model, for example `ollama pull qwen2.5:7b`.
3. Run:

```bash
python main.py --file input_transcripts/your_transcript.txt --ollama-model qwen2.5:7b
```

This writes `ollama_candidate_review.json`. It is kept separate from the final report. A future human-reviewed integration step can compare its suggestions with the hard-rule extraction.

## Medicine dictionary

- `data/medicines.csv` has canonical names, aliases, and type.
- `data/drug_classes.csv` contains treatment classes such as anti-inflammatory, antibiotic, and antihistamine.
- Add clinic-approved generic names, local brand names, and carefully reviewed ASR variants to these files.
- Do **not** add arbitrary speech fragments as a quick fix.

## Validation rules

The project flags, rather than fabricates:

- `MEDICINE_FRAGMENT_REJECTED`
- `MEDICINE_NOT_IN_SOURCE_QUOTE`
- `UNVERIFIED_MODEL_MEDICINE_CANDIDATE`
- `DRUG_CLASS_NOT_INDIVIDUAL_MEDICINE`
- `CONDITIONAL_ADVICE_NOT_PRESCRIPTION`
- `PRESCRIPTION_MISSING_DOSAGE/FREQUENCY/DURATION`
- `DOCTOR_QUESTION_NOT_CONFIRMED_BY_PATIENT`
- `SYMPTOM_ASSERTION_CONFLICT`
- `DIAGNOSIS_NOT_EXPLICITLY_STATED`
- `FOLLOW_UP_NOT_STATED`

## Evaluation plan for many samples

Do not tune only against one transcript. Build clinician-reviewed gold JSON for 30–50 de-identified transcripts.

1. Split the set into development and final test samples.
2. Clinician labels symptoms with status, medicines with context, investigations, and diagnoses.
3. Run `python main.py --evaluate --prediction ... --gold ...`.
4. Report precision, recall, and F1. Also separately review false medication positives.
5. Improve general rules/formulary/ASR vocabulary, then rerun all samples.

## Assumptions and limitations

- English speaker-labelled input is expected.
- Conversation ASR can contain errors; the original audio remains the source of truth for unclear medication names.
- The included formulary is intentionally small and is not a clinical drug database.
- The optional NER model is a candidate detector, not a diagnosis engine.
- This project must not be used as an autonomous medical decision system.
