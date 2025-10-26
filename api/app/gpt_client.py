import os
import json
import logging
import random
from typing import List

from dotenv import load_dotenv
from openai import OpenAI

from .models import MCQ
from .settings import QUESTIONS_PER_TEST
from .db_fire import load_bank

# ─── ENV & LOG ──────────────────────────────────────────────
load_dotenv()
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("questions")

# ─── Режим источника ────────────────────────────────────────
# firestore | gpt | fallback
QUESTION_SOURCE = os.getenv("QUESTION_SOURCE", "firestore").lower()

# GPT настройки (если включён)
MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
OPENAI_TIMEOUT = float(os.getenv("OPENAI_TIMEOUT", "12"))
USE_GPT = os.getenv("USE_GPT", "1").lower() in {"1", "true", "yes", "on"}
client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

# ─── Фоллбэк ────────────────────────────────────────────────
def _mcq(id_: str, q: str, options: list[str], correct_idx: int, tag: str, diff: int, expl: str) -> MCQ:
    return MCQ(
        id=id_,
        question=q,
        options=options,
        correct_index=correct_idx,
        topic_tag=tag,
        difficulty=diff,
        explanation=expl,
    )

def _math_l1() -> List[MCQ]:
    base = [
        _mcq("m1","Сколько будет 2 + 2?",["3","4","5","6"],1,"arith.addition",1,"2+2=4"),
        _mcq("m2","Сколько будет 7 − 3?",["3","4","5","6"],2,"arith.subtraction",1,"7−3=4"),
        _mcq("m3","1/2 + 1/4 = ?",["3/4","1/3","2/3","5/4"],0,"arith.fractions",2,"1/2+1/4=3/4"),
        _mcq("m4","Угол треугольника A=60°, B=60°. Чему C?",["30°","60°","90°","120°"],1,"geom.triangles",2,"180−(60+60)=60°"),
        _mcq("m5","Найдите x: x + 5 = 9",["3","4","5","6"],1,"algebra.linear",1,"x=4"),
    ]
    qs: List[MCQ] = []
    i = 6
    while len(qs) < QUESTIONS_PER_TEST:
        b = base[(len(qs)) % len(base)]
        qs.append(_mcq(f"m{i}", b.question, b.options, b.correct_index, b.topic_tag, b.difficulty, b.explanation))
        i += 1
    return qs

def _physics_l1() -> List[MCQ]:
    base = [
        _mcq("p1","Единица скорости в СИ?",["м/с","км/ч","м","Н"],0,"kinematics.units",1,"В СИ скорость — м/с"),
        _mcq("p2","Свободное падение без сопротивления: g ≈ ?",["9,8 м/с²","9,8 Н","9,8 кг","9,8 Дж"],0,"mechanics.g",1,"g≈9,8 м/с²"),
        _mcq("p3","Путь при равномерном движении s = ?",["v·t","m·a","F·s","v/t"],0,"kinematics.uniform",1,"s=v·t"),
    ]
    qs: List[MCQ] = []
    i = 4
    while len(qs) < QUESTIONS_PER_TEST:
        b = base[(len(qs)) % len(base)]
        qs.append(_mcq(f"p{i}", b.question, b.options, b.correct_index, b.topic_tag, b.difficulty, b.explanation))
        i += 1
    return qs

def _prog_l1() -> List[MCQ]:
    base = [
        _mcq("c1","Что выведет print(len(\"abc\"))?",["2","3","4","Ошибка"],1,"prog.strings",1,"len(\"abc\")=3"),
        _mcq("c2","Индекс первого элемента массива (обычно)?",["0","1","-1","2"],0,"prog.arrays",1,"Как правило, с 0"),
        _mcq("c3","Оператор % в программировании — это…",["Сложение","Деление","Остаток","Степень"],2,"prog.operators",1,"Остаток от деления"),
    ]
    qs: List[MCQ] = []
    i = 4
    while len(qs) < QUESTIONS_PER_TEST:
        b = base[(len(qs)) % len(base)]
        qs.append(_mcq(f"c{i}", b.question, b.options, b.correct_index, b.topic_tag, b.difficulty, b.explanation))
        i += 1
    return qs

def _fallback(subject: str, level: int, locale: str) -> List[MCQ]:
    s = subject.lower()
    if s == "math": return _math_l1()
    if s == "physics": return _physics_l1()
    if s == "programming": return _prog_l1()
    return _math_l1()

# ─── Валидация ─────────────────────────────────────────────
_BAD_OPT_TOKENS = ("все выше", "оба", "ни один", "всё выше")

def _validate_and_cast(raw_list: list) -> List[MCQ]:
    out: List[MCQ] = []
    seen_ids = set()
    for r in raw_list or []:
        try:
            opts = r.get("options", [])
            if not (isinstance(opts, list) and len(opts) == 4):
                continue
            opts = [str(o).strip() for o in opts]
            if any(o == "" for o in opts):
                continue
            if len(set(o.lower() for o in opts)) < 4:
                continue
            if any(any(bt in o.lower() for bt in _BAD_OPT_TOKENS) for o in opts):
                continue

            ci = r.get("correct_index")
            if not (isinstance(ci, int) and 0 <= ci <= 3):
                continue
            qtext = (r.get("question") or "").strip()
            if not qtext:
                continue

            qid = str(r.get("id") or f"q{len(out)+1}")
            if qid in seen_ids:
                qid = f"{qid}_{len(out)+1}"
            seen_ids.add(qid)

            out.append(
                MCQ(
                    id=qid,
                    question=qtext,
                    options=opts,
                    correct_index=ci,
                    topic_tag=str(r.get("topic_tag") or "misc"),
                    difficulty=int(r.get("difficulty") or 1),
                    explanation=str(r.get("explanation") or ""),
                )
            )
        except Exception:
            continue
    return out

# ─── GPT (chat.completions) ────────────────────────────────
PROMPT = """Ты — генератор школьных тестов (MCQ) для предмета: {subject}.
Язык интерфейса: {locale}. Уровень: {level} (1=базовый … 5=олимпиадный).
Правила:
- Ровно {n} вопросов.
- В каждом вопросе 4 варианта и ровно 1 правильный.
- Не используй варианты вида «все выше», «оба верны», «ни один».
- Темы строго из школьной программы по предмету/уровню.
- Указывай topic_tag в стиле subject.topic (пример: algebra.linear).
- К каждому вопросу дай короткое explanation (1–2 строки).
- Ответ СТРОГО одним JSON по схеме:
{{
  "subject": "{subject}",
  "level": {level},
  "locale": "{locale}",
  "questions": [
    {{
      "id": "str", "question": "str",
      "options": ["str","str","str","str"],
      "correct_index": 0,
      "topic_tag": "str",
      "difficulty": 1,
      "explanation": "str"
    }}
  ]
}}
Никакого текста вне JSON.
"""

def _extract_json(text: str) -> dict:
    if not text:
        return {}
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        chunk = text[start : end + 1]
        try:
            return json.loads(chunk)
        except Exception:
            pass
    try:
        return json.loads(text)
    except Exception:
        return {}

def _from_gpt(subject: str, level: int, locale: str) -> List[MCQ]:
    if not USE_GPT:
        raise RuntimeError("GPT disabled")
    log.info("GPT (chat): generating %d MCQs for %s L%d %s", QUESTIONS_PER_TEST, subject, level, locale)
    resp = client.chat.completions.create(
        model=MODEL,
        messages=[
            {"role": "system", "content": "Отвечай строго в JSON. Никакого текста вне JSON."},
            {"role": "user", "content": PROMPT.format(subject=subject, locale=locale, level=level, n=QUESTIONS_PER_TEST)},
        ],
        temperature=0.2,
        max_tokens=2000,
        timeout=OPENAI_TIMEOUT,
    )
    text = (resp.choices[0].message.content or "").strip()
    data = _extract_json(text) or {}
    return _validate_and_cast((data or {}).get("questions", []))

# ─── Единая точка входа ────────────────────────────────────
def generate_mcq(subject: str, level: int, locale: str) -> List[MCQ]:
    """
    1) Если QUESTION_SOURCE=firestore — берём банк из Firestore (doc: {subject}_{level}_{locale}, field: questions),
       случайно выбираем 20.
    2) Если QUESTION_SOURCE=gpt — пробуем GPT (chat).
    3) Иначе — локальный фоллбэк.
    Во всех случаях количество вопросов ровно QUESTIONS_PER_TEST.
    """
    need = QUESTIONS_PER_TEST

    # Firestore
    if QUESTION_SOURCE == "firestore":
        bank = load_bank(subject, level, locale)
        if bank:
            log.info("FS: loaded bank %s/%s lvl=%s -> %d items", subject, locale, level, len(bank))
            random.shuffle(bank)
            mcq = _validate_and_cast(bank)[:need]
            if len(mcq) == need:
                return mcq
            log.warning("FS: after validation only %d, filling from GPT/fallback", len(mcq))

    # GPT
    if QUESTION_SOURCE in {"gpt", "firestore"}:
        try:
            mcq = _from_gpt(subject, level, locale)
            if len(mcq) < need:
                log.warning("GPT: got %d, filling from fallback", len(mcq))
                mcq.extend(_fallback(subject, level, locale)[: (need - len(mcq))])
            return mcq[:need]
        except Exception as e:
            log.exception("GPT failed: %s", e)

    # Локальный фоллбэк
    log.info("Using local fallback")
    return _fallback(subject, level, locale)
