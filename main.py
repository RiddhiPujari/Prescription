from __future__ import annotations
import argparse,json,sys
from pathlib import Path
from app.config import DEFAULT_MODEL_NAME,DEFAULT_MODEL_THRESHOLD
from app.evaluation import evaluate
from app.pipeline import process
ROOT=Path(__file__).resolve().parent

def parse():
    p=argparse.ArgumentParser(description='Clinical Consultation Extractor v4 - traceable, safety-first extraction.')
    p.add_argument('--file',type=Path,help='One speaker-labelled .txt transcript.')
    p.add_argument('--input-dir',type=Path,default=ROOT/'input_transcripts')
    p.add_argument('--output-dir',type=Path,default=ROOT/'output')
    p.add_argument('--no-model',action='store_true',help='Disable optional biomedical NER. Rules/formulary still run.')
    p.add_argument('--offline',action='store_true',help='Use cached model files only.')
    p.add_argument('--model-name',default=DEFAULT_MODEL_NAME)
    p.add_argument('--model-threshold',type=float,default=DEFAULT_MODEL_THRESHOLD)
    p.add_argument('--no-docx',action='store_true')
    p.add_argument('--ollama-model',help='Optional local Ollama model. Produces sidecar candidate JSON only; never automatically merged.')
    p.add_argument('--evaluate',action='store_true')
    p.add_argument('--prediction',type=Path);p.add_argument('--gold',type=Path)
    return p.parse_args()

def main():
    a=parse()
    if a.evaluate:
        if not a.prediction or not a.gold:raise SystemExit('Use --evaluate --prediction <structured.json> --gold <gold.json>')
        print(json.dumps(evaluate(a.prediction,a.gold),indent=2));return
    files=[a.file] if a.file else sorted(a.input_dir.glob('*.txt'))
    if not files:print('No .txt transcripts found.');return
    print('Clinical Consultation Extractor v4')
    print('Speaker aliases: Dr/Doctor/Physician -> DOCTOR; P/Pt/Patient -> PATIENT')
    print('Safety gate: only source-verified, formulary-verified medicines can enter DOCX.')
    errors=[]
    for path in files:
        if not path.exists():errors.append(f'{path}: not found');continue
        print(f'Processing: {path.name}')
        try:
            out=process(path,a.output_dir,use_model=not a.no_model,model_name=a.model_name,threshold=a.model_threshold,offline=a.offline,docx=not a.no_docx,ollama_model=a.ollama_model)
            print('Completed:',out)
        except Exception as e:
            errors.append(f'{path.name}: {e}');print('ERROR:',e)
    if errors:
        print('\nSome files were not processed:\n'+'\n'.join('- '+x for x in errors));sys.exit(1)
    print('\nDone. Review raw transcript, JSON, validation flags, rejected candidates, and DOCX before clinical use.')
if __name__=='__main__':main()
