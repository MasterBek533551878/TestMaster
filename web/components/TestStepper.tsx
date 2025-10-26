'use client';
import { useEffect, useMemo, useState } from 'react';
import type { MCQ } from '../lib/api';

type Props = {
  attemptId: string;
  questions: MCQ[];
  /** Коллбек получит массив ответов (индексы 0–3; -1 = не отвечено). */
  onSubmit: (answers: number[]) => Promise<void>;
};

export default function TestStepper({ attemptId, questions, onSubmit }: Props) {
  const [i, setI] = useState(0); // текущий индекс вопроса
  const [answers, setAnswers] = useState<number[]>(
    () => Array(questions.length).fill(-1)
  );
  const [flags, setFlags] = useState<boolean[]>(
    () => Array(questions.length).fill(false) // «не уверен»
  );
  const [submitting, setSubmitting] = useState(false);

  // ключ для автосейва
  const storageKey = useMemo(() => `attempt:${attemptId}`, [attemptId]);

  // восстановление прогресса
  useEffect(() => {
    try {
      const saved = localStorage.getItem(storageKey);
      if (saved) {
        const p = JSON.parse(saved);
        if (Array.isArray(p.answers) && p.answers.length === questions.length) {
          setAnswers(p.answers);
        }
        if (Array.isArray(p.flags) && p.flags.length === questions.length) {
          setFlags(p.flags);
        }
        if (typeof p.i === 'number') {
          const idx = Math.max(0, Math.min(p.i, questions.length - 1));
          setI(idx);
        }
      }
    } catch {
      /* ignore */
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [storageKey]);

  // автосейв при изменениях
  useEffect(() => {
    try {
      localStorage.setItem(storageKey, JSON.stringify({ i, answers, flags }));
    } catch {
      /* ignore */
    }
  }, [storageKey, i, answers, flags]);

  if (!questions.length) {
    return <div className="tm-container">Нет вопросов.</div>;
  }

  const q = questions[i];
  const canPrev = i > 0;
  const canNext = i < questions.length - 1;

  const select = (optIndex: number) => {
    setAnswers((a) => {
      const c = a.slice();
      c[i] = optIndex;
      return c;
    });
  };

  const toggleFlag = () => {
    setFlags((f) => {
      const c = f.slice();
      c[i] = !c[i];
      return c;
    });
  };

  const next = () => setI((x) => Math.min(x + 1, questions.length - 1));
  const prev = () => setI((x) => Math.max(x - 1, 0));

  const answeredCount = answers.filter((v) => v !== -1).length;
  const progress = Math.round((answeredCount / questions.length) * 100);

  const finish = async () => {
    setSubmitting(true);
    try {
      await onSubmit(answers);
      localStorage.removeItem(storageKey);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="tm-container">
      <header className="tm-header">
        <div className="tm-meta">Вопрос {i + 1} из {questions.length}</div>
        <div className="tm-meta">{progress}%</div>
      </header>

      <div className="tm-progress">
        <div className="tm-progress-bar" style={{ width: `${progress}%` }} />
      </div>

      <article className="tm-card">
        <h2 className="tm-question">{q.question}</h2>

        <ul className="tm-options">
          {q.options.map((opt, idx) => {
            const active = answers[i] === idx;
            return (
              <li key={idx}>
                <button
                  type="button"
                  className={`tm-opt ${active ? 'is-active' : ''}`}
                  onClick={() => select(idx)}
                >
                  {opt}
                </button>
              </li>
            );
          })}
        </ul>

        <div className="tm-actions">
          <button type="button" className="tm-btn" onClick={toggleFlag}>
            {flags[i] ? 'Снять «не уверен»' : 'Отметить «не уверен»'}
          </button>

          <div className="tm-actions-right">
            <button
              type="button"
              className="tm-btn"
              onClick={prev}
              disabled={!canPrev}
            >
              Назад
            </button>

            {canNext ? (
              <button type="button" className="tm-btn tm-btn-primary" onClick={next}>
                Далее
              </button>
            ) : (
              <button
                type="button"
                className="tm-btn tm-btn-primary"
                onClick={finish}
                disabled={submitting}
              >
                Завершить тест
              </button>
            )}
          </div>
        </div>

        {/* Навигационные чипы */}
        <div className="tm-chips">
          {questions.map((_, idx) => {
            const here = idx === i;
            const done = answers[idx] !== -1;
            return (
              <button
                key={idx}
                type="button"
                className={`tm-chip ${here ? 'is-here' : ''} ${done ? 'is-done' : ''} ${flags[idx] ? 'is-flagged' : ''}`}
                onClick={() => setI(idx)}
                title={flags[idx] ? 'Отмечен как «не уверен»' : undefined}
              >
                {idx + 1}
              </button>
            );
          })}
        </div>
      </article>
    </div>
  );
}
