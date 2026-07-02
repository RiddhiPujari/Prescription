from __future__ import annotations
import json
from pathlib import Path

def _values(record:dict,key:str)->set[str]:
    raw=record.get(key,[])
    out=set()
    for item in raw:
        out.add((item.get('value') if isinstance(item,dict) else str(item)).casefold())
    return out

def evaluate(prediction:Path,gold:Path)->dict:
    pred=json.loads(prediction.read_text(encoding='utf-8')); truth=json.loads(gold.read_text(encoding='utf-8'))
    keys=['active_symptoms','denied_symptoms','current_medications','conditional_medication_recommendations','provisional_diagnosis','differential_considerations','investigations_advised','follow_up_instructions']
    rows={}
    for key in keys:
        p=_values(pred,key); g={str(x).casefold() for x in truth.get(key,[])}
        tp=len(p&g); fp=len(p-g); fn=len(g-p)
        precision=tp/(tp+fp) if tp+fp else 0.0; recall=tp/(tp+fn) if tp+fn else 0.0
        f1=(2*precision*recall/(precision+recall)) if precision+recall else 0.0
        rows[key]={'precision':round(precision,3),'recall':round(recall,3),'f1':round(f1,3),'tp':tp,'fp':fp,'fn':fn}
    return rows
