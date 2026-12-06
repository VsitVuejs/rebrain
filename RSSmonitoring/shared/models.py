from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class NewsMessage(BaseModel):
    """Контракт сообщения monitor -> worker через очередь.

    Достаточно данных для NER: заголовок и текст плюс метаданные.
    """

    source: str
    topic: str
    title: str
    link: str
    published_at: datetime
    text: str = ""
