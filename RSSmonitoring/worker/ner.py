"""NER-обработка текста новости моделью SpaCy ru_core_news_sm."""

from __future__ import annotations

import spacy
from spacy.language import Language

ENTITY_LABELS = {"PER", "ORG", "LOC"}


def load_model() -> Language:
    """Модель загружается ОДИН раз при старте воркера (тяжёлая — не на каждое сообщение)."""
    return spacy.load("ru_core_news_sm")


def extract_entities(nlp: Language, title: str, text: str) -> list[tuple[str, str, int]]:
    """Возвращает агрегированные сущности: [(text, label, count), ...]."""
    doc = nlp(f"{title}. {text}".strip())
    counts: dict[tuple[str, str], int] = {}
    for ent in doc.ents:
        if ent.label_ not in ENTITY_LABELS:
            continue
        name = ent.text.strip()
        if not name:
            continue
        key = (name, ent.label_)
        counts[key] = counts.get(key, 0) + 1
    return [(name, label, count) for (name, label), count in counts.items()]
