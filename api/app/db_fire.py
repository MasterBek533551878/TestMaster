# api/app/db_fire.py
import os
from typing import List, Optional, Dict, Any
from dotenv import load_dotenv

load_dotenv()

from google.cloud import firestore  # type: ignore

# Один общий клиент на процесс
_client: Optional[firestore.Client] = None

def get_db() -> firestore.Client:
    """Возвращает singleton-клиент Firestore.
    Если GCP_PROJECT не задан, проект берётся из ADC/JSON-ключа."""
    global _client
    if _client is None:
        project = os.getenv("GCP_PROJECT") or None
        _client = firestore.Client(project=project)
    return _client

FS_COLLECTION = os.getenv("FS_COLLECTION", "banks")

def load_bank(subject: str, level: int, locale: str, collection: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Читает документ {collection}/{subject}_{level}_{locale} и возвращает questions как list[dict].
    Пример: banks/math_1_ru
    """
    coll = collection or FS_COLLECTION
    doc_id = f"{subject.lower()}_{int(level)}_{locale.lower()}"
    snap = get_db().collection(coll).document(doc_id).get()
    if not snap.exists:
        return []
    data = snap.to_dict() or {}
    questions = data.get("questions", [])
    if not isinstance(questions, list):
        return []
    out: List[Dict[str, Any]] = []
    for item in questions:
        if isinstance(item, dict):
            out.append(item)
        else:
            # на всякий случай приводим совместимые объекты к dict
            try:
                out.append(dict(item))
            except Exception:
                continue
    return out
