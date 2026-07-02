from __future__ import annotations
import json
from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from app.schemas import ClinicalItem, ClinicalRecord, Medication, QualityFlag

def dump_json(path: Path, obj) -> None:
    if hasattr(obj,'model_dump'): data=obj.model_dump(mode='json')
    else: data=[x.model_dump(mode='json') if hasattr(x,'model_dump') else x for x in obj]
    path.write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf-8')

def _set_cell(cell,text,bold=False):
    p=cell.paragraphs[0]; p.paragraph_format.space_after=Pt(0)
    r=p.add_run(str(text)); r.bold=bold; r.font.size=Pt(8.1)

def _quote(item: ClinicalItem, limit=150):
    if not item.evidence:return 'Not available'
    ev=item.evidence[0]; text=' '.join(ev.text.split())
    if len(text)>limit:text=text[:limit-3].rstrip()+'...'
    return f"{ev.speaker}, line {ev.line_number}: {text}"

def _section(doc,title,items,empty='Not mentioned in the transcript.'):
    doc.add_heading(title,level=1)
    if not items:
        doc.add_paragraph(empty); return
    for item in items:
        p=doc.add_paragraph(style='List Bullet')
        status=item.assertion.value.replace('_',' ')
        p.add_run(f"[{status}] ").bold=True
        p.add_run(item.value)
        extra=[]
        if item.duration: extra.append(f"duration: {item.duration}")
        if item.notes: extra.append(item.notes)
        if extra:p.add_run(' - '+'; '.join(extra))
        p.add_run(f" [source: {_quote(item,120)}]")

def _med_table(doc,title,meds,empty='Not mentioned in the transcript.'):
    doc.add_heading(title,level=1)
    if not meds:
        doc.add_paragraph(empty); return
    table=doc.add_table(rows=1,cols=7); table.style='Table Grid'
    for cell,head in zip(table.rows[0].cells,['Medicine','Context','Verification','Dose','Frequency','Duration','Source quote']): _set_cell(cell,head,True)
    for med in meds:
        row=table.add_row().cells
        vals=[med.value,med.context.replace('_',' '),med.verification.replace('_',' '),med.dosage or 'Not stated',med.frequency or 'Not stated',med.duration_of_use or 'Not stated',_quote(med)]
        for cell,val in zip(row,vals):_set_cell(cell,val)

def _flags(doc,flags):
    # Keep the heading, validation table and its rows together on a new page.
    doc.add_page_break()
    doc.add_heading('Validation and quality checks',level=1)
    if not flags:
        doc.add_paragraph('No validation flags were generated. Clinical review is still required.'); return
    table=doc.add_table(rows=1,cols=3);table.style='Table Grid'
    for cell,head in zip(table.rows[0].cells,['Severity','Code','Flag']):_set_cell(cell,head,True)
    for flag in flags:
        row=table.add_row().cells
        _set_cell(row[0],flag.severity.value.upper());_set_cell(row[1],flag.code);_set_cell(row[2],flag.message)

def create_docx(path: Path, record: ClinicalRecord, flags:list[QualityFlag]):
    doc=Document(); sec=doc.sections[0]
    for attr in ('top_margin','bottom_margin'):setattr(sec,attr,Inches(.55))
    sec.left_margin=Inches(.58);sec.right_margin=Inches(.58)
    styles=doc.styles; styles['Normal'].font.name='Aptos';styles['Normal'].font.size=Pt(9.2)
    title=doc.add_heading('Consultation Extraction Summary',level=0);title.alignment=WD_ALIGN_PARAGRAPH.CENTER
    p=doc.add_paragraph();p.add_run('Safety note: ').bold=True;p.add_run('Automated documentation support only. Not a medical prescription or diagnosis. A qualified clinician must review this draft.')
    meta=doc.add_paragraph();meta.add_run('Source transcript: ').bold=True;meta.add_run(record.source_file);meta.add_run('\nExtraction mode: ').bold=True;meta.add_run(record.extraction_mode);meta.add_run('\nBiomedical candidate model: ').bold=True;meta.add_run(record.model_name or 'Disabled');meta.add_run('\nModel status: ').bold=True;meta.add_run('Loaded' if record.model_loaded else 'Not loaded / rules-and-formulary run')
    doc.add_paragraph('Evidence rule: every item shown below is linked to a speaker and source line. Raw model fragments and unverified candidates are excluded from this report and remain only in the audit JSON.')
    _section(doc,'Patient complaints',record.chief_complaints)
    _section(doc,'Confirmed current symptoms',record.active_symptoms)
    _section(doc,'Possible / uncertain symptoms',record.uncertain_symptoms)
    _section(doc,'Denied symptoms',record.denied_symptoms)
    _section(doc,'Baseline or historical symptoms',record.baseline_symptoms)
    _section(doc,'Past medical history',record.past_medical_history)
    doc.add_heading('Allergies',level=1)
    if record.allergy_status=='denied':doc.add_paragraph('Patient denied allergies in response to an allergy question.')
    elif record.allergies:_section(doc,'',record.allergies)
    else:doc.add_paragraph('Not mentioned or not confirmed in the transcript.')
    _med_table(doc,'Current medications reported by patient',record.current_medications)
    _med_table(doc,'New medicines prescribed during this consultation',record.prescribed_medications)
    _med_table(doc,'Conditional medication recommendations (not complete prescriptions)',record.conditional_medication_recommendations)
    _med_table(doc,'Stopped / historical medications',record.stopped_medications)
    _section(doc,'Treatment classes / non-drug treatment advice',record.treatment_classes)
    _section(doc,'Clinical findings actually stated',record.clinical_findings,'No completed examination, vital sign, laboratory, or imaging finding was stated.')
    _section(doc,'Investigations recommended',record.investigations_advised)
    _section(doc,'Provisional diagnosis explicitly stated',record.provisional_diagnosis)
    _section(doc,'Possible / rule-out conditions (not confirmed diagnosis)',record.differential_considerations)
    _section(doc,'Lifestyle / safety advice',record.lifestyle_advice)
    _section(doc,'Follow-up instructions',record.follow_up_instructions)
    _flags(doc,flags)
    doc.add_heading('Limitations',level=1)
    for note in record.limitations:doc.add_paragraph(note,style='List Bullet')
    doc.save(path)
