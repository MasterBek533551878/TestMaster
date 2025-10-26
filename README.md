# TestMaster (demo)


Демо‑проект: предмет → 5 уровней → тест 20 MCQ → результат + советы. Без таймера.


## Запуск
- API: Python 3.12, FastAPI
- Web: Next.js + TypeScript


### API
```bash
cd api
cp .env.example .env
# Укажите OPENAI_API_KEY в .env
pipx install uvicorn poetry || pip install uvicorn fastapi pydantic python-dotenv
# Если используете poetry:
# poetry install
# poetry run uvicorn app.main:app --reload --port 8000
# Иначе (pip):
uvicorn app.main:app --reload --port 8000