from __future__ import annotations
from dataclasses import dataclass

@dataclass(frozen=True)
class NerSpan:
    text: str
    label: str
    score: float
    start: int
    end: int

class BiomedicalNER:
    """Optional candidate finder. Final decisions remain rule/formulary-gated."""
    def __init__(self, model_name: str, threshold: float, local_files_only: bool = False):
        self.model_name = model_name
        self.threshold = threshold
        self.local_files_only = local_files_only
        self._pipe = None

    def load(self) -> None:
        # Load explicitly so --offline is respected for both the model and tokenizer.
        from transformers import AutoModelForTokenClassification, AutoTokenizer, pipeline
        tokenizer = AutoTokenizer.from_pretrained(self.model_name, local_files_only=self.local_files_only)
        model = AutoModelForTokenClassification.from_pretrained(self.model_name, local_files_only=self.local_files_only)
        self._pipe = pipeline(
            'token-classification',
            model=model,
            tokenizer=tokenizer,
            aggregation_strategy='simple',
        )

    def find(self, text: str) -> list[NerSpan]:
        if self._pipe is None:
            return []
        spans = []
        for item in self._pipe(text):
            score = float(item.get('score', 0.0))
            if score < self.threshold:
                continue
            spans.append(NerSpan(
                text=str(item.get('word', '')).strip(),
                label=str(item.get('entity_group', item.get('entity', ''))),
                score=score,
                start=int(item.get('start', 0)),
                end=int(item.get('end', 0)),
            ))
        return spans

def rebuild_span(source: str, start: int, end: int) -> str:
    """Expand a raw model span to whole nearby words; used only for audit/rejection."""
    start = max(0, start)
    end = min(len(source), end)
    while start > 0 and (source[start - 1].isalnum() or source[start - 1] in '-/ '):
        start -= 1
    while end < len(source) and (source[end].isalnum() or source[end] in '-/ '):
        end += 1
    return ' '.join(source[start:end].strip(' ,.;:()[]{}').split())
