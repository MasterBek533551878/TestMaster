'use client';

import { useEffect, useState } from 'react';
import Link from 'next/link';
import { adviseAttempt, type Advice, type AttemptResult } from '@/lib/api';

export default function ResultPage({ params }: { params: { attemptId: string } }) {
  const attemptId = params.attemptId;

  const [result, setResult] = useState<AttemptResult | null>(null);
  const [advice, setAdvice] = useState<Advice | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [loadingAdvice, setLoadingAdvice] = useState<boolean>(true);

  // Загружаем сохранённый результат
  useEffect(() => {
    try {
      const raw = sessionStorage.getItem(`result:${attemptId}`);
      if (raw) setResult(JSON.parse(raw));
    } catch {}
  }, [attemptId]);

  // Советы: кэш или сеть
  useEffect(() => {
    let mounted = true;
    (async () => {
      try {
        setLoadingAdvice(true);
        const cached = sessionStorage.getItem(`advice:${attemptId}`);
        if (cached) {
          try {
            const a = JSON.parse(cached) as Advice;
            if (mounted) setAdvice(a);
            setLoadingAdvice(false);
            return;
          } catch {}
        }
        const live = await adviseAttempt(attemptId);
        if (!mounted) return;
        setAdvice(live);
        try {
          sessionStorage.setItem(`advice:${attemptId}`, JSON.stringify(live));
        } catch {}
      } catch (e: any) {
        if (!mounted) return;
        setErr(e?.message || String(e));
      } finally {
        if (mounted) setLoadingAdvice(false);
      }
    })();
    return () => {
      mounted = false;
    };
  }, [attemptId]);

  if (!result) {
    return (
      <main className="tm-container">
        <h3>Результат попытки #{attemptId}</h3>
        <p>Не найден локально. Пройдите тест ещё раз.</p>
        <Link href="/">На главную</Link>
      </main>
    );
  }

  const pct = (n: number, d: number) => (d > 0 ? Math.round((n / d) * 100) : 0);

  return (
    <main className="tm-container">
      <section style={{ marginBottom: 16 }}>
        <h2 style={{ fontSize: 20, fontWeight: 700, marginBottom: 8 }}>
          Результат попытки #{result.attempt_id}
        </h2>
        <p style={{ margin: '6px 0' }}>
          Верных: <b>{result.correct}</b> из <b>{result.total}</b> ({pct(result.correct, result.total)}%).
        </p>
        <p style={{ margin: '6px 0' }}>
          {result.passed
            ? '✅ Порог 80% достигнут — уровень пройден.'
            : '❌ Порог 80% не достигнут — попробуйте ещё.'}
        </p>
        {result.next_level_unlocked ? (
          <p style={{ margin: '6px 0' }}>
            Открылся следующий уровень: L{result.next_level_unlocked}.
          </p>
        ) : null}
      </section>

      {/* Темы — теперь карточка с тёмным текстом */}
      {Array.isArray(result.topics) && result.topics.length > 0 && (
        <section className="tm-card" style={{ marginBottom: 20 }}>
          <h4 style={{ fontWeight: 600, marginBottom: 8 }}>Темы</h4>
          <ul style={{ paddingLeft: 18, margin: 0 }}>
            {result.topics.map((t, i) => (
              <li key={i} style={{ marginBottom: 4 }}>
                {t.tag}: {t.correct}/{t.total} ({pct(t.correct, t.total)}%)
              </li>
            ))}
          </ul>
        </section>
      )}

      <hr style={{ margin: '16px 0', border: 0, borderTop: '1px solid #e5e7eb' }} />

      {/* Советы — тоже карточка */}
      <section className="tm-card">
        <h3 style={{ fontSize: 18, fontWeight: 700, marginBottom: 8 }}>Советы</h3>
        {err && <p style={{ color: 'crimson', marginBottom: 8 }}>{err}</p>}

        {loadingAdvice && !advice ? (
          <p>Загрузка советов…</p>
        ) : advice ? (
          <div style={{ display: 'grid', gap: 14 }}>
            {!!advice.summary && (
              <p style={{ margin: 0, color: '#374151' }}>{advice.summary}</p>
            )}

            {!!advice.improve_now?.length && (
              <section>
                <div style={{ fontWeight: 600, marginBottom: 6 }}>Подтянуть срочно:</div>
                <ul style={{ paddingLeft: 18, margin: 0 }}>
                  {advice.improve_now.map((t, i) => (
                    <li key={i} style={{ marginBottom: 4 }}>
                      {t.topic} — точность {Math.round(t.accuracy * 100)}%
                      {t.next_drill ? ` → мини-дрилл: ${t.next_drill.count} вопросов` : ''}
                    </li>
                  ))}
                </ul>
              </section>
            )}

            {!!advice.strengthen?.length && (
              <section>
                <div style={{ fontWeight: 600, marginBottom: 6 }}>Усилить:</div>
                <ul style={{ paddingLeft: 18, margin: 0 }}>
                  {advice.strengthen.map((t, i) => (
                    <li key={i} style={{ marginBottom: 4 }}>
                      {t.topic} — {Math.round(t.accuracy * 100)}%
                    </li>
                  ))}
                </ul>
              </section>
            )}

            {!!advice.maintain?.length && (
              <section>
                <div style={{ fontWeight: 600, marginBottom: 6 }}>Поддерживать:</div>
                <ul style={{ paddingLeft: 18, margin: 0 }}>
                  {advice.maintain.map((t, i) => (
                    <li key={i} style={{ marginBottom: 4 }}>
                      {t.topic} — {Math.round(t.accuracy * 100)}%
                    </li>
                  ))}
                </ul>
              </section>
            )}

            {!!advice.resources?.length && (
              <section>
                <div style={{ fontWeight: 600, marginBottom: 6 }}>Источники:</div>
                <ul style={{ paddingLeft: 18, margin: 0 }}>
                  {advice.resources.map((r, i) => (
                    <li key={i} style={{ marginBottom: 6 }}>
                      <a href={r.url} target="_blank" rel="noreferrer">
                        {r.title}
                      </a>{' '}
                      ({r.minutes} мин, уровень {r.level}) — {r.topic}
                      {r.what_to_read ? (
                        <div style={{ fontSize: 13, color: '#6b7280' }}>{r.what_to_read}</div>
                      ) : null}
                    </li>
                  ))}
                </ul>
              </section>
            )}
          </div>
        ) : (
          <p>Советы отсутствуют.</p>
        )}
      </section>

      <div style={{ marginTop: 16 }}>
        <Link href="/">← К выбору предмета</Link>
      </div>
    </main>
  );
}
