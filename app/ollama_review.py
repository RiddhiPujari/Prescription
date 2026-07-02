from __future__ import annotations
import json
from urllib import request, error
from pathlib import Path

PROMPT = '''You are a clinical documentation review assistant. Read the speaker-labelled transcript below. Return JSON only with possible symptoms, medication mentions, investigations, diagnoses, and follow-up instructions. Every item must include an exact source quote and line number. Do not invent any diagnosis, dose, frequency, duration, or advice. This is an untrusted candidate review and will not be merged automatically.\n\nTRANSCRIPT:\n'''

def run_ollama_review(transcript_path: Path, model: str, url: str='http://localhost:11434/api/generate') -> dict:
    body=json.dumps({'model':model,'prompt':PROMPT+transcript_path.read_text(encoding='utf-8'),'format':'json','stream':False}).encode('utf-8')
    req=request.Request(url,data=body,headers={'Content-Type':'application/json'},method='POST')
    try:
        with request.urlopen(req,timeout=180) as response:
            payload=json.loads(response.read().decode('utf-8'))
    except error.URLError as exc:
        raise RuntimeError('Could not reach local Ollama. Start Ollama first, then retry. Details: '+str(exc)) from exc
    raw=payload.get('response','{}')
    try:return json.loads(raw)
    except json.JSONDecodeError:return {'raw_response':raw,'parse_error':'Ollama response was not valid JSON.'}
