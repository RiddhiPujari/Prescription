from __future__ import annotations
from app.schemas import ClinicalRecord, QualityFlag, Severity

def validate(record: ClinicalRecord) -> list[QualityFlag]:
    flags=[]
    if not any(t.speaker_role=='doctor' for t in record.transcript_turns):
        flags.append(QualityFlag(code='DOCTOR_LABEL_NOT_FOUND',severity=Severity.WARNING,field='transcript_turns',message='No Dr/Doctor/Physician/Clinician speaker label was detected. Doctor-side plans and medication context may be incomplete.'))
    if not any(t.speaker_role=='patient' for t in record.transcript_turns):
        flags.append(QualityFlag(code='PATIENT_LABEL_NOT_FOUND',severity=Severity.WARNING,field='transcript_turns',message='No P/Pt/Patient/Caller speaker label was detected. Patient-reported symptoms may be incomplete.'))
    for med in record.prescribed_medications:
        for attr,label in [('dosage','dosage'),('frequency','frequency'),('duration_of_use','duration')]:
            if not getattr(med,attr):
                flags.append(QualityFlag(code=f'PRESCRIPTION_MISSING_{attr.upper()}',severity=Severity.WARNING,field='prescribed_medications',related_values=[med.value],evidence=med.evidence,message=f"'{med.value}' is in a doctor prescription context but {label} was not explicitly stated. Do not invent it."))
    if record.conditional_medication_recommendations:
        flags.append(QualityFlag(code='CONDITIONAL_ADVICE_NOT_PRESCRIPTION',severity=Severity.INFO,field='conditional_medication_recommendations',related_values=[m.value for m in record.conditional_medication_recommendations],message='Conditional medication advice is listed separately and is not treated as a complete prescription.'))
    if record.treatment_classes:
        flags.append(QualityFlag(code='DRUG_CLASS_NOT_INDIVIDUAL_MEDICINE',severity=Severity.INFO,field='treatment_classes',related_values=[x.value for x in record.treatment_classes],message='Drug classes are listed as treatment advice, not as individual medicines.'))
    rejected=[x for x in record.rejected_candidates if 'FRAGMENT' in x.reason]
    if rejected:
        flags.append(QualityFlag(code='MEDICINE_FRAGMENT_REJECTED',severity=Severity.INFO,field='rejected_candidates',related_values=sorted({x.value for x in rejected}),message='Low-quality or fragmented candidate spans were rejected and kept out of the DOCX report.'))
    unverified=[x for x in record.rejected_candidates if 'UNVERIFIED' in x.reason]
    if unverified:
        flags.append(QualityFlag(code='UNVERIFIED_MODEL_MEDICINE_CANDIDATE',severity=Severity.INFO,field='rejected_candidates',related_values=sorted({x.value for x in unverified})[:10],message='Some optional-model candidates did not match the local formulary and were retained only in the audit JSON, not the DOCX.'))
    if record.unresolved_prescription_sentences:
        flags.append(QualityFlag(code='PRESCRIPTION_CONTEXT_WITHOUT_VERIFIED_DRUG',severity=Severity.WARNING,field='unresolved_prescription_sentences',evidence=[e for item in record.unresolved_prescription_sentences for e in item.evidence],message='A doctor prescription-like statement had no local-formulary verified drug. Review source audio/transcript instead of guessing.'))
    if not record.provisional_diagnosis:
        flags.append(QualityFlag(code='DIAGNOSIS_NOT_EXPLICITLY_STATED',severity=Severity.INFO,field='provisional_diagnosis',message='No explicit/provisional diagnosis was extracted. Possible rule-out conditions are recorded separately when stated.'))
    if not record.follow_up_instructions:
        flags.append(QualityFlag(code='FOLLOW_UP_NOT_STATED',severity=Severity.INFO,field='follow_up_instructions',message='No explicit follow-up or return instruction was found.'))
    active={x.value.casefold() for x in record.active_symptoms}; denied={x.value.casefold() for x in record.denied_symptoms}
    for name in sorted(active & denied):
        flags.append(QualityFlag(code='SYMPTOM_ASSERTION_CONFLICT',severity=Severity.WARNING,field='symptoms',related_values=[name],message=f"'{name}' was extracted as both confirmed and denied. Review timing/context."))
    return flags
