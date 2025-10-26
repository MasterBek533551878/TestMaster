from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from uuid import uuid4
from collections import defaultdict
from typing import List, Optional
import random
import os

from .advice_client import generate_advice
from .models import (
    AttemptCreate,
    AttemptCreated,
    AttemptSubmit,
    AttemptResult,
    AdviseRequest,
    Advice,
    MCQ,
    TopicStat,
)
from .settings import PASS_THRESHOLD, QUESTIONS_PER_TEST
from . import store
from .db_fire import load_bank

# ▶︎ авторизация и прогресс
from .auth import (
    router as auth_router,          # /auth/register, /auth/login, /me
    get_current_user,               # Depends -> dict с {"id": user_id, ...}
    get_user_progress,              # (user_id) -> dict {subject: last_passed_level}
    bump_user_progress,             # (user_id, subject, passed_level) -> int
)

app = FastAPI(title="TestMaster API")

# Подключаем роуты авторизации
app.include_router(auth_router, prefix="")

# CORS: читаем список доменов из переменной окружения CORS_ORIGINS
# пример: https://your-frontend.onrender.com,http://localhost:3000
CORS_ORIGINS = [
    o.strip()
    for o in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000"
    ).split(",")
    if o.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],  # важно для Authorization
)

# ────────────────────────────────────────────────────────────────────────────────
# Утилиты вопросов/ответов

def _coerce_correct_index(raw_idx) -> Optional[int]:
    """Приводим индекс правильного ответа из банка к 0..3 (поддержка 1..4 и строк)."""
    if raw_idx is None:
        return None
    try:
        idx = int(raw_idx)
    except Exception:
        return None
    if idx in (1, 2, 3, 4):
        idx -= 1
    if idx not in (0, 1, 2, 3):
        return None
    return idx

def _coerce_client_choice(raw_idx) -> Optional[int]:
    """Приводим индекс, пришедший от клиента, к 0..3 (на случай 1..4)."""
    return _coerce_correct_index(raw_idx)

def _validate_and_cast(raw_list: list) -> List[MCQ]:
    """Мягкая нормализация вопросов из Firestore -> MCQ."""
    out: List[MCQ] = []
    seen_ids = set()

    for r in raw_list or []:
        try:
            qid = str(r.get("id") or r.get("_id") or r.get("doc_id") or "").strip()
            if not qid or qid in seen_ids:
                continue

            question = str(r.get("question") or r.get("q") or "").strip()
            if not question:
                continue

            options_raw = r.get("options") or r.get("variants") or r.get("answers") or []
            if not isinstance(options_raw, list):
                continue
            options = [str(o).strip() for o in options_raw if str(o).strip()]
            if len(options) < 4:
                continue
            if len(options) > 4:
                options = options[:4]

            raw_idx = (
                r.get("correct_index")
                or r.get("answer_index")
                or r.get("answer")
                or r.get("correct")
            )
            correct_index = _coerce_correct_index(raw_idx)
            if correct_index is None:
                continue

            topic_tag = str(
                r.get("topic_tag") or r.get("topic") or r.get("tag") or "misc"
            ).strip() or "misc"

            try:
                difficulty = int(r.get("difficulty", 1))
            except Exception:
                difficulty = 1
            difficulty = max(1, min(5, difficulty))

            explanation = str(r.get("explanation") or "").strip()

            out.append(
                MCQ(
                    id=qid,
                    question=question,
                    options=options,
                    correct_index=correct_index,
                    topic_tag=topic_tag,
                    difficulty=difficulty,
                    explanation=explanation,
                )
            )
            seen_ids.add(qid)

        except Exception:
            continue

    return out

# ────────────────────────────────────────────────────────────────────────────────
# Эндпойнты тестов (требуют авторизацию через Bearer JWT)

@app.post("/attempts", response_model=AttemptCreated)
def create_attempt(
    body: AttemptCreate,
    user = Depends(get_current_user),  # ← требует валидный токен
):
    # 0) Гейтинг: L>1 доступен только если пройден L−1
    progress = get_user_progress(user["id"])  # {subject: last_passed_level}
    last = int(progress.get(body.subject, 0))
    required = max(0, body.level - 1)
    if body.level > 1 and last < required:
        raise HTTPException(
            status_code=403,
            detail=f"Level {body.level} is locked. Pass level {required} first."
        )

    # 1) Загружаем банк
    bank_raw = load_bank(body.subject, body.level, body.locale)
    if not bank_raw:
        raise HTTPException(
            status_code=404,
            detail=f"No Firestore questions for {body.subject}/{body.level}/{body.locale}",
        )

    # 2) Валидируем/нормализуем
    questions_all = _validate_and_cast(bank_raw)
    if not questions_all:
        raise HTTPException(status_code=422, detail="Bank questions invalid")

    # 3) Берём случайные QUESTIONS_PER_TEST (или меньше)
    questions = (
        random.sample(questions_all, QUESTIONS_PER_TEST)
        if len(questions_all) > QUESTIONS_PER_TEST
        else questions_all[:]
    )

    attempt_id = str(uuid4())
    store.ATTEMPTS[attempt_id] = {
        "user_id": user["id"],
        "subject": body.subject,
        "level": body.level,
        "locale": body.locale,
        "questions": [q.model_dump() for q in questions],
        "answers": [],
        "stats": {},
        "result": {},
    }
    return {"attempt_id": attempt_id, "questions": questions}

@app.get("/attempts/{attempt_id}", response_model=AttemptCreated)
def get_attempt(
    attempt_id: str,
    user = Depends(get_current_user),  # auth
):
    data = store.ATTEMPTS.get(attempt_id)
    if not data:
        raise HTTPException(status_code=404, detail="Attempt not found")

    # не отдаём чужую попытку
    if data.get("user_id") and data["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Forbidden")

    return {"attempt_id": attempt_id, "questions": data["questions"]}

@app.post("/attempts/{attempt_id}/submit", response_model=AttemptResult)
def submit_attempt(
    attempt_id: str,
    body: AttemptSubmit,
    user = Depends(get_current_user),  # auth
):
    data = store.ATTEMPTS.get(attempt_id)
    if not data:
        raise HTTPException(status_code=404, detail="Attempt not found")

    if data.get("user_id") and data["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Forbidden")

    q_by_id = {q["id"]: q for q in data["questions"]}
    correct = 0
    topic_totals = defaultdict(int)
    topic_correct = defaultdict(int)

    saved_answers = []
    for a in body.answers:
        q = q_by_id.get(a.question_id)
        if not q:
            continue

        # приводим клиентский индекс к 0..3
        ci = _coerce_client_choice(a.choice_index)
        if ci is None:
            continue

        is_ok = (ci == int(q["correct_index"]))
        correct += int(is_ok)
        topic_totals[q["topic_tag"]] += 1
        topic_correct[q["topic_tag"]] += int(is_ok)
        saved_answers.append(
            {"question_id": a.question_id, "choice_index": ci, "ok": is_ok}
        )

    total = len(data["questions"]) or QUESTIONS_PER_TEST
    passed = (correct / total) >= PASS_THRESHOLD
    next_level_unlocked = data["level"] + 1 if passed and data["level"] < 5 else None

    topics_stats: List[TopicStat] = [
        TopicStat(tag=t, correct=int(topic_correct[t]), total=int(topic_totals[t]))
        for t in topic_totals
    ]

    data["answers"] = saved_answers
    data["stats"] = {"topics": [ts.model_dump() for ts in topics_stats]}
    data["result"] = {
        "correct": correct,
        "total": total,
        "passed": passed,
        "next_level_unlocked": next_level_unlocked,
    }

    # 4) Если сдал — обновляем прогресс в БД (Firestore) на этом пользователе
    if passed:
        bump_user_progress(user["id"], data["subject"], data["level"])

    return AttemptResult(
        attempt_id=attempt_id,
        correct=correct,
        total=total,
        passed=passed,
        next_level_unlocked=next_level_unlocked,
        topics=topics_stats or None,
    )

@app.post("/attempts/{attempt_id}/advise", response_model=Advice)
def advise(
    attempt_id: str,
    body: AdviseRequest,
    user = Depends(get_current_user),  # auth
):
    data = store.ATTEMPTS.get(attempt_id)
    if not data or "stats" not in data:
        return Advice(summary="", improve_now=[], strengthen=[], maintain=[], resources=[])
    if data.get("user_id") and data["user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Forbidden")

    topics = data["stats"].get("topics", [])
    advice_dict = generate_advice(subject=data["subject"], locale=data["locale"], topics=topics)
    return advice_dict

@app.get("/health")
def health():
    return {"ok": True}
