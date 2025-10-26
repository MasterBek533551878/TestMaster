from pydantic import BaseModel, Field, HttpUrl
from typing import List, Literal, Optional, Dict

Locale = Literal['ru', 'uz']

class MCQ(BaseModel):
    id: str
    question: str
    options: List[str] = Field(min_length=4, max_length=4)
    correct_index: int = Field(ge=0, le=3)
    topic_tag: str
    difficulty: int = Field(ge=1, le=5)
    explanation: str = ""

# ─── USER / PROGRESS ────────────────────────────────────────────────────────────
class UserRegister(BaseModel):
    name: Optional[str] = ""
    email: Optional[str] = ""

class UserRegistered(BaseModel):
    user_id: str

class UserProgress(BaseModel):
    user_id: str
    # progress: subject -> last_passed_level
    progress: Dict[str, int] = {}

# ─── ATTEMPTS ──────────────────────────────────────────────────────────────────
class AttemptCreate(BaseModel):
    subject: str
    level: int = Field(ge=1, le=5)
    locale: Locale = 'ru'
    user_id: Optional[str] = None

class AttemptCreated(BaseModel):
    attempt_id: str
    questions: List[MCQ]

class Answer(BaseModel):
    question_id: str
    choice_index: int = Field(ge=0, le=3)

class AttemptSubmit(BaseModel):
    answers: List[Answer]

class TopicStat(BaseModel):
    tag: str
    correct: int = Field(ge=0)
    total: int = Field(ge=0)

class AttemptResult(BaseModel):
    attempt_id: str
    correct: int
    total: int
    passed: bool
    next_level_unlocked: Optional[int] = None
    topics: Optional[List[TopicStat]] = None

# ─── ADVICE ─────────────────────────────────────────────────────────────────────
class NextDrill(BaseModel):
    count: int = Field(ge=5, le=30)
    mix: Dict[str, int] = Field(default_factory=dict)

class ImproveNowItem(BaseModel):
    topic: str
    accuracy: float = Field(ge=0, le=1)
    next_drill: Optional[NextDrill] = None

class StrengthenItem(BaseModel):
    topic: str
    accuracy: float = Field(ge=0, le=1)

class MaintainItem(BaseModel):
    topic: str
    accuracy: float = Field(ge=0, le=1)

class ResourceItem(BaseModel):
    topic: str
    title: str
    url: HttpUrl
    minutes: int = Field(ge=1, le=120)
    level: int = Field(ge=1, le=5)
    what_to_read: Optional[str] = ""

class AdviseRequest(BaseModel):
    attempt_id: str

class Advice(BaseModel):
    summary: Optional[str] = ""
    improve_now: List[ImproveNowItem] = []
    strengthen: List[StrengthenItem] = []
    maintain: List[MaintainItem] = []
    resources: List[ResourceItem] = []
