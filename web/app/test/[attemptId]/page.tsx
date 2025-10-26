'use client';

import { useEffect, useState } from 'react';
import {
  getAttempt,
  submitAttempt,
  adviseAttempt,
  type MCQ,
  type Answer,
} from '@/lib/api';
import TestStepper from '@/components/TestStepper';
import { useRouter } from 'next/navigation';

export default function TestPage({ params }: { params: { attemptId: string } }) {
  const attemptId = params.attemptId;
  const router = useRouter();

  const [loading, setLoading] = useState(true);
  const [questions, setQuestions] = useState<MCQ[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let mounted = true;
    (async () => {
      try {
        setLoading(true);
        const data = await getAttempt(attemptId);
        if (!mounted) return;
        setQuestions(data.questions);
        setLoading(false);
      } catch (e: any) {
        if (!mounted) return;
        setError(`Не удалось загрузить попытку: ${e?.message || String(e)}`);
        setLoading(false);
      }
    })();
    return () => {
      mounted = false;
    };
  }, [attemptId]);

  const handleSubmit = async (selected: number[]) => {
    // Преобразуем массив индексов в Answer[] (пропуская -1 = не отвечено)
    const payload: Answer[] = selected
      .map((choice_index, idx) =>
        choice_index >= 0
          ? { question_id: questions[idx].id, choice_index }
          : null
      )
      .filter(Boolean) as Answer[];

    // 1) Отправляем ответы — сервер сохранит статистику по темам
    const result = await submitAttempt(attemptId, payload);
    sessionStorage.setItem(`result:${attemptId}`, JSON.stringify(result));

    // 2) Запрашиваем советы ИИ и сохраняем для страницы результата (не обязательно, но быстрее UX)
    try {
      const advice = await adviseAttempt(attemptId);
      sessionStorage.setItem(`advice:${attemptId}`, JSON.stringify(advice));
    } catch {
      // тихо игнорируем — страница результата сама может запросить /advise при отсутствии кэша
    }

    // 3) Переходим к результату
    router.push(`/result/${attemptId}`);
  };

  if (loading) {
    return <main style={{ padding: 24 }}>Загрузка…</main>;
  }
  if (error) {
    return (
      <main style={{ padding: 24, color: 'crimson' }}>
        {error}
      </main>
    );
  }

  return (
    <main className="p-4">
      <TestStepper
        attemptId={attemptId}
        questions={questions}
        onSubmit={handleSubmit}
      />
    </main>
  );
}
