from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path
from rapidfuzz import fuzz, process
from app.config import FRAGMENT_MIN_CHARS

@dataclass(frozen=True)
class LexiconEntry:
    canonical: str
    aliases: tuple[str, ...]
    kind: str


def norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.casefold()).strip()


def tokens_pattern(alias: str) -> re.Pattern[str]:
    parts = [re.escape(part) for part in norm(alias).split()]
    return re.compile(r"(?<![a-z0-9])" + r"[\s\-]*".join(parts) + r"(?![a-z0-9])", re.I)

class ClinicalLexicon:
    def __init__(self, medicine_path: Path, drug_class_path: Path, fragments_path: Path):
        self.medicines = self._load_medicines(medicine_path)
        self.drug_classes = self._load_drug_classes(drug_class_path)
        self.fragments = {norm(x) for x in fragments_path.read_text(encoding="utf-8").splitlines() if x.strip()} if fragments_path.exists() else set()
        self.medicine_alias_map = {norm(alias): entry for entry in self.medicines for alias in entry.aliases}

    @staticmethod
    def _split_aliases(value: str) -> tuple[str, ...]:
        return tuple(part.strip() for part in value.split("|") if part.strip())

    def _load_medicines(self, path: Path) -> list[LexiconEntry]:
        out=[]
        with path.open(newline='', encoding='utf-8') as f:
            for row in csv.DictReader(f):
                canonical=row['canonical_name'].strip()
                aliases=(canonical,) + self._split_aliases(row.get('aliases',''))
                out.append(LexiconEntry(canonical, tuple(dict.fromkeys(aliases)), row.get('kind','medicine')))
        return out

    def _load_drug_classes(self, path: Path) -> list[LexiconEntry]:
        out=[]
        with path.open(newline='', encoding='utf-8') as f:
            for row in csv.DictReader(f):
                canonical=row['canonical_name'].strip()
                aliases=(canonical,) + self._split_aliases(row.get('aliases',''))
                out.append(LexiconEntry(canonical, tuple(dict.fromkeys(aliases)), 'drug_class'))
        return out

    def phrase_is_fragment(self, phrase: str) -> bool:
        cleaned=norm(phrase)
        words=cleaned.split()
        return (not cleaned or len(cleaned.replace(' ','')) < FRAGMENT_MIN_CHARS or cleaned in self.fragments or any(word in self.fragments for word in words))

    def exact_medicine_matches(self, source_text: str) -> list[LexiconEntry]:
        found=[]
        for entry in self.medicines:
            if any(tokens_pattern(alias).search(source_text) for alias in entry.aliases):
                found.append(entry)
        return found

    def exact_drug_class_matches(self, source_text: str) -> list[LexiconEntry]:
        found=[]
        for entry in self.drug_classes:
            if any(tokens_pattern(alias).search(source_text) for alias in entry.aliases):
                found.append(entry)
        return found

    def source_contains_entry(self, source_text: str, entry: LexiconEntry) -> bool:
        return any(tokens_pattern(alias).search(source_text) for alias in entry.aliases)

    def fuzzy_medicine(self, phrase: str, score_cutoff: int = 92) -> LexiconEntry | None:
        candidate=norm(phrase)
        if self.phrase_is_fragment(candidate):
            return None
        result=process.extractOne(candidate, list(self.medicine_alias_map), scorer=fuzz.ratio, score_cutoff=score_cutoff)
        return self.medicine_alias_map[result[0]] if result else None
