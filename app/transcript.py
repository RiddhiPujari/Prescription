from __future__ import annotations

import re
from pathlib import Path
from app.config import DOCTOR_ALIASES, PATIENT_ALIASES
from app.schemas import Evidence, TranscriptTurn

LINE_RE = re.compile(r"^\s*([^:]{1,40})\s*:\s*(.*)$")

def label_role(label: str) -> str:
    clean = re.sub(r"[^a-z]", "", label.casefold())
    if clean in DOCTOR_ALIASES:
        return "doctor"
    if clean in PATIENT_ALIASES:
        return "patient"
    return "unknown"

def load_transcript(path: Path) -> list[TranscriptTurn]:
    turns: list[TranscriptTurn] = []
    current: TranscriptTurn | None = None
    for line_no, raw in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        text = raw.strip()
        if not text:
            continue
        match = LINE_RE.match(text)
        if match:
            speaker, statement = match.groups()
            current = TranscriptTurn(
                turn_id=len(turns)+1,
                line_number=line_no,
                speaker=speaker.strip(),
                speaker_role=label_role(speaker),
                text=statement.strip(),
            )
            turns.append(current)
        elif current is not None:
            current.text = f"{current.text} {text}".strip()
    if not turns:
        raise ValueError("No speaker-labelled lines found. Use lines like: Dr: ... or P: ...")
    return turns

def evidence(turn: TranscriptTurn) -> Evidence:
    return Evidence(turn_id=turn.turn_id, line_number=turn.line_number, speaker=turn.speaker, speaker_role=turn.speaker_role, text=turn.text)

def sentences(text: str) -> list[str]:
    value = re.sub(r"\s+", " ", text).strip()
    if not value:
        return []
    return [part.strip() for part in re.split(r"(?<=[.?!])\s+", value) if part.strip()]

def is_question(text: str) -> bool:
    lower = text.casefold()
    return text.strip().endswith("?") or bool(re.match(r"^(do|does|did|have|has|are|is|any|what|when|where|how|can|could|would)\b", lower))
