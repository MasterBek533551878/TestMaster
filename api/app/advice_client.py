import os
import json
import logging
from typing import List, Dict, Any

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("advice")

MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
client = OpenAI(api_key=os.environ.get("OPENAI_API_KEY"))

# ---- Белый список ресурсов (по тегам тем) ----
RESOURCES: Dict[str, Dict[str, list[dict]]] = {
    "math": {
        "arith.addition": [
            {"title": "Khan: Addition", "url": "https://www.khanacademy.org/math/arithmetic/arith-review", "minutes": 15, "level": 1},
        ],
        "arith.fractions": [
            {"title": "Khan: Fractions", "url": "https://www.khanacademy.org/math/arithmetic/fraction-arithmetic", "minutes": 20, "level": 1},
        ],
        "geom.triangles": [
            {"title": "Triangles basics", "url": "https://www.khanacademy.org/math/geometry", "minutes": 25, "level": 1},
        ],
        "algebra.linear": [
            {"title": "Linear equations", "url": "https://www.khanacademy.org/math/algebra", "minutes": 20, "level": 1},
        ],
    },
    "physics": {
        "kinematics.units": [
            {"title": "SI units", "url": "https://thephysicsclassroom.com", "minutes": 15, "level": 1},
        ],
        "mechanics.g": [
            {"title": "Free fall", "url": "https://thephysicsclassroom.com", "minutes": 15, "level": 1},
        ],
        "kinematics.uniform": [
            {"title": "Uniform motion", "url": "https://thephysicsclassroom.com", "minutes": 20, "level": 1},
        ],
    },
    "programming": {
        "prog.strings": [
            {"title": "Strings basics (Python)", "url": "https://www.w3schools.com/python/python_strings.asp", "minutes": 15, "level": 1},
        ],
        "prog.arrays": [
            {"title": "Lists / arrays (Python)", "url": "https://www.w3schools.com/python/python_lists.asp", "minutes": 20, "level": 1},
        ],
        "prog.operators": [
            {"title": "Operators (Python)", "url": "https://www.w3schools.com/python/python_operators.asp", "minutes": 15, "level": 1},
        ],
    },
}

SYSTEM = (
    "Ты — тьютор. Дай краткие, конкретные рекомендации строго в JSON по схеме. "
    "Без какого-либо текста вне JSON. Пиши по-русски."
)

USER_TMPL = """Данные попытки (без персональных данных):
subject = {subject}
locale = {locale}
accuracy_by_topic = {accuracy_json}

Используй только эти источники (белый список) при формировании поля resources.
Выбирай самые релевантные слабым темам (improve_now), максимум 5 штук.
Список источников:
{resources_json}

Пороги:
- improve_now: accuracy < 0.60
- strengthen:  0.60 ≤ accuracy < 0.80
- maintain:    accuracy ≥ 0.80

Верни СТРОГО JSON со следующими полями:
{{
  "summary": "краткая рекомендация",
  "improve_now": [{{"topic": "str", "accuracy": 0.0-1.0, "next_drill": {{"count": 5..30, "mix": {{...}}}}}}, ...],
  "strengthen":  [{{"topic": "str", "accuracy": 0.0-1.0}}, ...],
  "maintain":    [{{"topic": "str", "accuracy": 0.0-1.0}}, ...],
  "resources":   [{{"topic": "str", "title": "str", "url": "str", "minutes": int, "level": int, "what_to_read": "str?"}}, ...]
}}
Никаких пояснений вне JSON.
"""

def _calc_accuracy(topics: List[dict]) -> List[dict]:
    out = []
    for t in topics or []:
        tot = max(1, int(t.get("total", 0)))
        acc = float(t.get("correct", 0)) / tot
        out.append({"topic": str(t.get("tag", "misc")), "accuracy": round(acc, 4)})
    return out

def _fallback(subject: str, accs: List[dict]) -> dict:
    improve_now, strengthen, maintain, res = [], [], [], []
    for x in accs:
        a = x["accuracy"]
        if a < 0.60:
            improve_now.append({"topic": x["topic"], "accuracy": a, "next_drill": {"count": 10, "mix": {"l1": 80, "l2": 20}}})
        elif a < 0.80:
            strengthen.append({"topic": x["topic"], "accuracy": a})
        else:
            maintain.append({"topic": x["topic"], "accuracy": a})

    subj = subject.lower()
    for x in improve_now + strengthen:
        for item in RESOURCES.get(subj, {}).get(x["topic"], [])[:1]:
            res.append({"topic": x["topic"], **item})

    summary = "Сфокусируйся на слабых темах, затем укрепи средние."
    return {"summary": summary, "improve_now": improve_now, "strengthen": strengthen, "maintain": maintain, "resources": res[:5]}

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

def generate_advice(subject: str, locale: str, topics: List[dict]) -> dict:
    accs = _calc_accuracy(topics)
    if not accs:
        return {"summary": "", "improve_now": [], "strengthen": [], "maintain": [], "resources": []}

    try:
        resources_map = RESOURCES.get(subject.lower(), {})
        payload = USER_TMPL.format(
            subject=subject,
            locale=locale,
            accuracy_json=json.dumps(accs, ensure_ascii=False),
            resources_json=json.dumps(resources_map, ensure_ascii=False),
        )

        log.info("ADVICE GPT (chat): subject=%s topics=%d model=%s", subject, len(accs), MODEL)
        resp = client.chat.completions.create(
            model=MODEL,
            messages=[
                {"role": "system", "content": SYSTEM},
                {"role": "user", "content": payload},
            ],
            temperature=0.1,
            max_tokens=1000,
            timeout=20,
        )

        text = (resp.choices[0].message.content or "").strip()
        data = _extract_json(text)

        if not isinstance(data, dict):
            data = {}
        for k in ("improve_now", "strengthen", "maintain", "resources"):
            if k not in data or not isinstance(data.get(k), list):
                data[k] = []
        if "summary" not in data or not isinstance(data["summary"], str):
            data["summary"] = ""

        # фильтр ресурсов по белому списку
        allowed_urls = {r["url"] for lst in resources_map.values() for r in lst}
        data["resources"] = [r for r in data["resources"] if r.get("url") in allowed_urls][:5]

        # только ожидаемые ключи
        keep = {"summary", "improve_now", "strengthen", "maintain", "resources"}
        data = {k: v for k, v in data.items() if k in keep}

        return data

    except Exception as e:
        log.exception("ADVICE GPT failed (chat), fallback used (%s)", e)
        return _fallback(subject, accs)
