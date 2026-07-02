from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Iterable

from app.config import (
    CONDITIONAL_MEDICATION_CUES, CURRENT_MEDICATION_CUES,
    FINDING_CUES, FOLLOW_UP_CUES, INVESTIGATION_PATTERNS, LIFESTYLE_CUES, PLAN_CUES,
    PRESCRIPTION_CUES, STOPPED_MEDICATION_CUES,
)
from app.lexicon import ClinicalLexicon, LexiconEntry, norm
from app.ner import BiomedicalNER, rebuild_span
from app.schemas import Assertion, ClinicalItem, ClinicalRecord, Medication, RejectedCandidate, TranscriptTurn
from app.transcript import evidence, is_question, sentences

NEGATION = re.compile(r"\b(no|not|never|without|denies|denied|don't|do not|didn't|did not|haven't|have not|wouldn't|would not)\b", re.I)
UNCERTAIN = re.compile(r"\b(maybe|might|may|could|i think|not sure|kind of|a little|starting|possibly|imagining)\b", re.I)
BASELINE = re.compile(r"\b(usual|fairly often|chronic|baseline|not any more than usual|always)\b", re.I)
DURATION = re.compile(r"\b(?:for|since|over|past)\s+(?:the\s+last\s+)?(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|a couple(?: of)?|couple)\s+(?:days?|weeks?|months?|hours?)\b", re.I)
DOSE = re.compile(r"\b\d+(?:\.\d+)?\s*(?:mcg|mg|g|ml|units?|iu|puffs?)\b", re.I)
FREQ = re.compile(r"\b(?:once|twice|three times|four times)\s+(?:daily|a day|per day)|\bevery\s+\d+\s+hours\b|\b(?:od|bd|tds|qid|prn)\b", re.I)
USE_DURATION = re.compile(r"\bfor\s+(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+(?:days?|weeks?|months?)\b", re.I)


def _contains_any(text: str, cues: Iterable[str]) -> bool:
    lower=text.casefold()
    return any(cue in lower for cue in cues)

def _add_unique(items: list, item, key_fn=lambda x: norm(x.value)) -> None:
    key=key_fn(item)
    for old in items:
        if key_fn(old)==key:
            for ev in item.evidence:
                if ev not in old.evidence:
                    old.evidence.append(ev)
            if getattr(item,'duration',None) and not getattr(old,'duration',None):
                old.duration=item.duration
            return
    items.append(item)

def _item(value: str, turn: TranscriptTurn, *, assertion=Assertion.AFFIRMED, category='clinical_item', method='rules', confidence=0.9, duration=None, notes=None) -> ClinicalItem:
    return ClinicalItem(value=value, assertion=assertion, category=category, extraction_method=method, confidence=confidence, duration=duration, notes=notes, evidence=[evidence(turn)])

def _sentence_turn(turn: TranscriptTurn, text: str) -> TranscriptTurn:
    """Preserve line/speaker metadata but cite only the relevant sentence."""
    return turn.model_copy(update={'text': text.strip()})

def _med(entry: LexiconEntry, turn: TranscriptTurn, context: str, *, action=None) -> Medication:
    text=turn.text
    return Medication(
        value=entry.canonical, category='medication', assertion=Assertion.AFFIRMED,
        context=context, extraction_method='formulary_and_context_rules', confidence=0.97,
        verification='formulary_verified',
        dosage=(DOSE.search(text).group(0) if DOSE.search(text) else None),
        frequency=(FREQ.search(text).group(0) if FREQ.search(text) else None),
        duration_of_use=(USE_DURATION.search(text).group(0) if USE_DURATION.search(text) else None),
        evidence=[evidence(turn)], details={'action': action} if action else {},
    )

def _med_context(turn: TranscriptTurn) -> tuple[str | None, str | None]:
    lower=turn.text.casefold()
    if turn.speaker_role=='patient':
        if _contains_any(lower, STOPPED_MEDICATION_CUES): return 'stopped_medication', 'patient_stopped_history'
        if _contains_any(lower, CURRENT_MEDICATION_CUES): return 'current_medication', 'patient_reported'
    if turn.speaker_role=='doctor':
        if _contains_any(lower, CONDITIONAL_MEDICATION_CUES): return 'conditional_recommendation', 'conditional_advice'
        for cue in PRESCRIPTION_CUES:
            if re.search(rf"\b{re.escape(cue)}\b", lower): return 'new_prescription', cue
    return None, None

def _assertion_for_patient_sentence(sentence: str, concept: str, aliases: list[str]) -> Assertion:
    lower=sentence.casefold()
    if concept=='reduced appetite' and re.search(r"haven't been eating|have not been eating|didn't eat much|not hungry", lower):
        return Assertion.AFFIRMED
    if concept=='reduced sense of taste' and re.search(r"couldn't taste|could not taste|can't taste|cannot taste", lower):
        return Assertion.AFFIRMED
    if BASELINE.search(lower): return Assertion.BASELINE
    # Direct phrases such as "no fever" or "no chest pain" are denials.
    # Check actual transcript aliases, not the normalised concept name.
    for alias in aliases:
        alias_pattern = re.escape(alias.casefold())
        if re.search(rf"\b(?:no|not|never|without)\b[^.?!]{{0,45}}{alias_pattern}(?![a-z])", lower):
            return Assertion.DENIED
    if UNCERTAIN.search(lower): return Assertion.UNCERTAIN
    return Assertion.AFFIRMED

def _load_concepts(path: Path) -> dict[str,list[str]]:
    return json.loads(path.read_text(encoding='utf-8'))

def _mentions_concept(sentence: str, aliases: list[str]) -> bool:
    # Remove common conversational fillers before matching phrases. This is
    # general normalisation, not a transcript-specific word replacement.
    cleaned = re.sub(r"\b(?:really|very|just|kind of|a little|bit)\b", " ", sentence.casefold())
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return any(re.search(r"(?<![a-z])" + re.escape(alias.casefold()) + r"(?![a-z])", cleaned) for alias in aliases)

def _extract_symptoms(record: ClinicalRecord, turns: list[TranscriptTurn], concepts: dict[str,list[str]]) -> None:
    """Extract only Patient-side statements and preserve assertion state.

    A Doctor question is not an active symptom. A short following P reply can
    confirm or deny the last asked concept.
    """
    pending: list[str] = []
    for turn in turns:
        if turn.speaker_role == 'doctor':
            pending = []
            for sent in sentences(turn.text) or [turn.text]:
                if is_question(sent):
                    pending = [name for name, aliases in concepts.items() if _mentions_concept(sent, aliases)]
            continue
        if turn.speaker_role != 'patient':
            continue
        for sent in sentences(turn.text) or [turn.text]:
            sturn = _sentence_turn(turn, sent)
            mentioned = [name for name, aliases in concepts.items() if _mentions_concept(sent, aliases)]
            direct_reply = sent.casefold().strip()
            reply_denied = bool(re.fullmatch(r"(?:no|nope|not really|i don't think so|i wouldn't say so)[.! ]*", direct_reply))
            reply_affirmed = bool(re.fullmatch(r"(?:yes|yeah|yep|i think so|kind of|a little)[.! ]*", direct_reply))
            if not mentioned and pending and (reply_denied or reply_affirmed):
                for name in pending:
                    assertion = Assertion.DENIED if reply_denied else Assertion.AFFIRMED
                    target = record.denied_symptoms if assertion == Assertion.DENIED else record.active_symptoms
                    _add_unique(target, _item(name, sturn, assertion=assertion, category='symptom', method='question_answer_link', confidence=0.91))
                pending = []
                continue
            for name in mentioned:
                assertion = _assertion_for_patient_sentence(sent, name, concepts[name])
                duration = DURATION.search(sent)
                entry = _item(name, sturn, assertion=assertion, category='symptom', method='patient_concept_rule', confidence=0.92, duration=duration.group(0) if duration else None)
                # Avoid showing the same symptom as both active and uncertain
                # merely because a later conversational filler says "I don't know".
                active_keys = {norm(x.value) for x in record.active_symptoms}
                baseline_keys = {norm(x.value) for x in record.baseline_symptoms}
                if assertion == Assertion.UNCERTAIN and norm(name) in active_keys:
                    continue
                if assertion == Assertion.UNCERTAIN and norm(name) in baseline_keys:
                    continue
                target = {
                    Assertion.AFFIRMED: record.active_symptoms,
                    Assertion.UNCERTAIN: record.uncertain_symptoms,
                    Assertion.DENIED: record.denied_symptoms,
                    Assertion.BASELINE: record.baseline_symptoms,
                }[assertion]
                _add_unique(target, entry)
                if turn.turn_id <= 3 and assertion in {Assertion.AFFIRMED, Assertion.UNCERTAIN}:
                    _add_unique(record.chief_complaints, entry)
            pending = []

def _extract_history_allergy_findings_advice(record: ClinicalRecord, turns: list[TranscriptTurn]) -> None:
    for turn in turns:
        for sent in sentences(turn.text) or [turn.text]:
            sturn = _sentence_turn(turn, sent)
            lower = sent.casefold()
            if sturn.speaker_role == 'patient':
                if re.search(r"\b(i have|i'm diagnosed with|i am diagnosed with|history of)\b", lower):
                    for term, display in {
                        'reflux': 'Reflux', 'diabetes': 'Diabetes', 'hypertension': 'Hypertension',
                        'asthma': 'Asthma', 'enlarged prostate': 'Enlarged prostate',
                    }.items():
                        if term in lower:
                            _add_unique(record.past_medical_history, _item(display, sturn, category='past_medical_history', method='patient_history_rule'))
            if sturn.speaker_role == 'doctor':
                if 'allerg' in lower and is_question(sent):
                    record.allergy_status = 'asked_not_confirmed'
                if any(cue in lower for cue in FINDING_CUES) and not any(cue in lower for cue in PLAN_CUES):
                    _add_unique(record.clinical_findings, _item(sent, sturn, category='clinical_finding', method='doctor_finding_cue', confidence=0.80))
                if _contains_any(lower, LIFESTYLE_CUES):
                    _add_unique(record.lifestyle_advice, _item(sent, sturn, assertion=Assertion.PLANNED, category='lifestyle_or_safety_advice', method='doctor_advice_rule', confidence=0.86))
                if _contains_any(lower, FOLLOW_UP_CUES):
                    _add_unique(record.follow_up_instructions, _item(sent, sturn, assertion=Assertion.PLANNED, category='follow_up', method='doctor_followup_rule', confidence=0.84))
    for before, after in zip(turns, turns[1:]):
        if before.speaker_role == 'doctor' and 'allerg' in before.text.casefold() and after.speaker_role == 'patient':
            if re.search(r"\bno\b", after.text.casefold()):
                record.allergy_status = 'denied'

def _extract_investigations(record: ClinicalRecord, turns: list[TranscriptTurn]) -> None:
    for turn in turns:
        if turn.speaker_role != 'doctor':
            continue
        for sent in sentences(turn.text) or [turn.text]:
            sturn = _sentence_turn(turn, sent)
            lower = sent.casefold()
            if not _contains_any(lower, PLAN_CUES):
                continue
            matched = []
            for name, patterns in INVESTIGATION_PATTERNS.items():
                if any(re.search(pattern, lower, re.I) for pattern in patterns):
                    matched.append(name)
            if 'Chest X-ray' in matched and 'X-ray' in matched:
                matched.remove('X-ray')
            for name in matched:
                _add_unique(record.investigations_advised, _item(name, sturn, assertion=Assertion.PLANNED, category='investigation', method='doctor_plan_rule', confidence=0.96))

def _condition_from_sentence(sentence: str, cue: str) -> str | None:
    lower = sentence.casefold()
    start = lower.find(cue)
    if start < 0:
        return None
    tail = sentence[start + len(cue):]
    tail = re.split(r"\b(?:which|because|but|and|if|that)\b|[.;]", tail, 1, flags=re.I)[0]
    tail = re.sub(r"\b(?:just yet|at this stage|right now)\b", "", tail, flags=re.I)
    tail = ' '.join(tail.strip(' :,-').split())
    # Reject filler/verb-only fragments caused by conversational wording, e.g. "might be getting".
    reject = {'getting', 'starting', 'something', 'common', 'possible', 'infection'}
    words = tail.casefold().split()
    if len(words) == 1 and words[0] in reject:
        return None
    if 1 <= len(words) <= 6 and len(norm(tail)) >= 5:
        return tail
    return None

def _extract_diagnosis(record: ClinicalRecord, turns: list[TranscriptTurn]) -> None:
    for turn in turns:
        if turn.speaker_role != 'doctor':
            continue
        for sent in sentences(turn.text) or [turn.text]:
            sturn = _sentence_turn(turn, sent)
            lower = sent.casefold()
            for cue in ('rule out ', 'cannot rule out ', "can't rule out ", 'consider '):
                cond = _condition_from_sentence(sent, cue)
                if cond:
                    _add_unique(record.differential_considerations, _item(cond, sturn, assertion=Assertion.QUESTIONED, category='differential_or_rule_out', method='doctor_differential_cue', confidence=0.83))
            # Do not use the broad "might be" cue; in natural conversation it
            # frequently captures verb fragments (for example, "might be getting a cough").
            for cue in ('could be ', 'likely ', 'sounds like ', 'something called '):
                cond = _condition_from_sentence(sent, cue)
                if cond:
                    _add_unique(record.provisional_diagnosis, _item(cond, sturn, assertion=Assertion.UNCERTAIN, category='provisional_diagnosis', method='doctor_provisional_cue', confidence=0.80))
            for cue in ('diagnosis is ', 'this is '):
                cond = _condition_from_sentence(sent, cue)
                if cond:
                    _add_unique(record.provisional_diagnosis, _item(cond, sturn, category='explicit_diagnosis', method='doctor_diagnosis_cue', confidence=0.88))

def _audit_model_candidates(record: ClinicalRecord, turns: list[TranscriptTurn], model: BiomedicalNER | None, lexicon: ClinicalLexicon) -> None:
    if model is None: return
    for turn in turns:
        for span in model.find(turn.text):
            rebuilt=rebuild_span(turn.text,span.start,span.end)
            # The model may return fragments. Keep an audit trail but never surface failed candidates in DOCX.
            if lexicon.phrase_is_fragment(span.text) or lexicon.phrase_is_fragment(rebuilt):
                record.rejected_candidates.append(RejectedCandidate(value=span.text,source='biomedical_ner',reason='MEDICINE_FRAGMENT_REJECTED_OR_LOW_QUALITY_SPAN',evidence=[evidence(turn)]))
                continue
            # Any non-formulary drug-like model span remains an audit candidate only.
            if not lexicon.exact_medicine_matches(rebuilt) and not lexicon.fuzzy_medicine(rebuilt):
                record.rejected_candidates.append(RejectedCandidate(value=rebuilt,source='biomedical_ner',reason='UNVERIFIED_MODEL_CANDIDATE_NOT_IN_LOCAL_FORMULARY',evidence=[evidence(turn)]))

def _extract_medications(record: ClinicalRecord, turns: list[TranscriptTurn], lexicon: ClinicalLexicon) -> None:
    for turn in turns:
        for sent in sentences(turn.text) or [turn.text]:
            sturn = _sentence_turn(turn, sent)
            med_context, action = _med_context(sturn)
            # Drug classes are never individual medicines.
            for drug_class in lexicon.exact_drug_class_matches(sent):
                if sturn.speaker_role == 'doctor' and med_context in {'new_prescription', 'conditional_recommendation'}:
                    _add_unique(record.treatment_classes, _item(drug_class.canonical, sturn, assertion=Assertion.PLANNED, category='drug_class_or_treatment_advice', method='drug_class_lexicon', confidence=0.97))
            for entry in lexicon.exact_medicine_matches(sent):
                if not lexicon.source_contains_entry(sent, entry):
                    record.rejected_candidates.append(RejectedCandidate(value=entry.canonical, source='formulary_match', reason='MEDICINE_NOT_IN_SOURCE_QUOTE', evidence=[evidence(sturn)]))
                    continue
                if med_context is None:
                    record.rejected_candidates.append(RejectedCandidate(value=entry.canonical, source='formulary_match', reason='MEDICATION_CONTEXT_UNCLEAR', evidence=[evidence(sturn)]))
                    continue
                medicine = _med(entry, sturn, med_context, action=action)
                target = {
                    'current_medication': record.current_medications,
                    'new_prescription': record.prescribed_medications,
                    'conditional_recommendation': record.conditional_medication_recommendations,
                    'stopped_medication': record.stopped_medications,
                }[med_context]
                _add_unique(target, medicine, key_fn=lambda m: (norm(m.value), m.context))
            if sturn.speaker_role == 'doctor' and med_context == 'new_prescription' and not lexicon.exact_medicine_matches(sent):
                record.unresolved_prescription_sentences.append(_item(sent, sturn, category='unresolved_prescription_sentence', method='prescription_context_without_formulary_match', confidence=0.5))

def extract_record(source_file: str, turns: list[TranscriptTurn], project_root: Path, model: BiomedicalNER | None = None) -> ClinicalRecord:
    record=ClinicalRecord(source_file=source_file, model_name=(model.model_name if model else None), model_enabled=model is not None, model_loaded=model is not None, transcript_turns=turns)
    lexicon=ClinicalLexicon(project_root/'data'/'medicines.csv',project_root/'data'/'drug_classes.csv',project_root/'data'/'fragment_stop_words.txt')
    concepts=_load_concepts(project_root/'data'/'symptom_concepts.json')
    _extract_symptoms(record,turns,concepts)
    _extract_history_allergy_findings_advice(record,turns)
    _extract_investigations(record,turns)
    _extract_diagnosis(record,turns)
    _extract_medications(record,turns,lexicon)
    _audit_model_candidates(record,turns,model,lexicon)
    record.limitations=[
        'This is documentation support, not a diagnosis or prescription.',
        'Medication candidates must be both present in the source quote and matched to the local formulary before appearing in the DOCX.',
        'Drug classes and conditional recommendations are kept separate from complete prescriptions.',
        'ASR errors, code-mixed language, and unfamiliar local brand names can still require audio review.',
        'A qualified clinician must review the transcript, structured JSON, validation report, and DOCX before clinical use.',
    ]
    return record
