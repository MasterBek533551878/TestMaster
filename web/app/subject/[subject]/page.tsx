'use client';

import Link from 'next/link';
import { useEffect, useState, useCallback } from 'react';
import { getToken, me, type MeResponse } from '@/lib/api';
import { useRouter } from 'next/navigation';

export default function SubjectLevelsPage({ params }: { params: { subject: string } }) {
  const subject = params.subject;
  const router = useRouter();

  const [profile, setProfile] = useState<MeResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<string | null>(null);

  const fetchMe = useCallback(async () => {
    setErr(null);
    setLoading(true);
    try {
      const p = await me();
      setProfile(p);
    } catch (e: any) {
      const msg = String(e?.message ?? e);
      if (msg.includes('401')) {
        router.replace('/auth/login');
        return;
      }
      setErr(msg);
    } finally {
      setLoading(false);
    }
  }, [router]);

  useEffect(() => {
    if (!getToken()) {
      router.replace('/auth/login');
      return;
    }
    fetchMe();
  }, [fetchMe, router]);

  // Обновлять прогресс, когда возвращаемся на вкладку со страницы результата
  useEffect(() => {
    const onVis = () => {
      if (document.visibilityState === 'visible') fetchMe();
    };
    document.addEventListener('visibilitychange', onVis);
    return () => document.removeEventListener('visibilitychange', onVis);
  }, [fetchMe]);

  const last = profile?.progress?.[subject] ?? 0;

  const LevelCard = ({ level }: { level: number }) => {
    const locked = level > 1 && last < level - 1; // ← правильное правило
    return (
      <div
        style={{
          border: '1px solid #444',
          borderRadius: 12,
          padding: 24,
          minWidth: 260,
          textAlign: 'center',
          background: '#111',
        }}
      >
        <div style={{ fontSize: 28, marginBottom: 8 }}>L{level}</div>
        {locked ? (
          <div style={{ opacity: 0.8 }}>
            <span style={{ fontSize: 18 }}>🔒 Закрыт</span>
            <div style={{ fontSize: 13, color: '#999', marginTop: 4 }}>
              Пройдите L{level - 1}
            </div>
          </div>
        ) : (
          <Link
            href={`/level/${subject}/${level}`}
            className="tm-btn tm-btn-primary"
            style={{ display: 'inline-block' }}
          >
            Начать
          </Link>
        )}
      </div>
    );
  };

  return (
    <main className="tm-container">
      <h2 style={{ marginTop: 8 }}>Предмет: {subject}</h2>

      <div style={{ marginBottom: 10, display: 'flex', gap: 12, alignItems: 'center' }}>
        <button className="tm-btn" onClick={fetchMe} disabled={loading}>
          {loading ? 'Обновляем…' : 'Обновить'}
        </button>
        {profile && (
          <div style={{ color: '#9aa' }}>
            Пройдено: L{last || 0}
          </div>
        )}
      </div>

      {err && <p style={{ color: 'crimson' }}>{err}</p>}

      <div style={{ display: 'grid', gap: 16, gridTemplateColumns: 'repeat(5, minmax(220px, 1fr))' }}>
        {[1, 2, 3, 4, 5].map((lv) => (
          <LevelCard key={lv} level={lv} />
        ))}
      </div>
    </main>
  );
}
