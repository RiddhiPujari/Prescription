from __future__ import annotations
from datetime import datetime
from pathlib import Path
import shutil
from app.extractor import extract_record
from app.ner import BiomedicalNER
from app.reporting import create_docx,dump_json
from app.transcript import load_transcript
from app.validator import validate
from app.ollama_review import run_ollama_review

def process(path:Path, output_root:Path, *, use_model:bool, model_name:str, threshold:float, offline:bool, docx:bool, ollama_model:str|None=None) -> Path:
    root=Path(__file__).resolve().parents[1]; turns=load_transcript(path)
    model=None
    if use_model:
        model=BiomedicalNER(model_name,threshold,offline); model.load()
    run_dir=output_root/f"{path.stem}_{datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}";run_dir.mkdir(parents=True,exist_ok=False)
    shutil.copy2(path,run_dir/'raw_transcript.txt')
    record=extract_record(path.name,turns,root,model)
    flags=validate(record)
    dump_json(run_dir/'structured_clinical_data.json',record)
    dump_json(run_dir/'validation_report.json',flags)
    dump_json(run_dir/'rejected_candidates.json',record.rejected_candidates)
    if ollama_model:
        dump_json(run_dir/'ollama_candidate_review.json',run_ollama_review(path,ollama_model))
    if docx:create_docx(run_dir/'consultation_summary.docx',record,flags)
    return run_dir
