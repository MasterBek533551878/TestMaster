'use client';

import { useRouter } from 'next/navigation';
import { createAttempt, me, getToken } from '@/lib/api';
import { useEffect, useState } from 'react';

export default function LevelStart({ params }: { params: { subject: string; level: string } }) {
  const router = useRouter();
  const subject = params.subject;
  const level = parseInt(params.level, 10) || 1;

  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    // если нет токена — на страницу входа
    if (!getToken()) {
      router.replace('/auth/login');
    } else {
      // пробуем подтянуть профиль, чтобы убедиться, что токен валидный
      me().catch(() => router.replace('/auth/login'));
    }
  }, [router]);

  const start = async () => {
    setErr(null);
    setLoading(true);
    try {
      const res = await createAttempt({ subject, level, locale: 'ru' });
      router.push(`/test/${res.attempt_id}`);
    } catch (e: any) {
      const msg = String(e?.message ?? e);
      if (msg.includes('401')) {
        router.replace('/auth/login');
      } else if (msg.includes('403')) {
        setErr('Этот уровень пока закрыт. Сначала пройди предыдущий.');
      } else {
        setErr(`Ошибка при создании теста: ${msg}`);
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <main className="tm-container">
      <h2 style={{ marginTop: 8, marginBottom: 8 }}>Уровень {level}</h2>
      <p>20 вопросов, без таймера. Один правильный вариант из 4.</p>
      <button className="tm-btn tm-btn-primary" onClick={start} disabled={loading}>
        {loading ? 'Создаём…' : 'Начать тест'}
      </button>
      {err && <p style={{ color: 'crimson', marginTop: 12 }}>{err}</p>}
    </main>
  );
}
