'use client';

import { useState } from 'react';
import { authLogin } from '@/lib/api';
import { useRouter } from 'next/navigation';

export default function LoginPage() {
  const r = useRouter();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null); setLoading(true);
    try {
      await authLogin({ email, password });
      r.push('/'); // домой
    } catch (e: any) {
      setErr(`Ошибка входа: ${e?.message ?? e}`);
    } finally { setLoading(false); }
  };

  return (
    <main className="tm-container" style={{ maxWidth: 420 }}>
      <h2>Вход</h2>
      <form onSubmit={onSubmit} style={{ display: 'grid', gap: 12 }}>
        <input placeholder="Email" type="email" value={email} onChange={e=>setEmail(e.target.value)} required />
        <input placeholder="Пароль" type="password" value={password} onChange={e=>setPassword(e.target.value)} required />
        <button type="submit" className="tm-btn tm-btn-primary" disabled={loading}>
          {loading ? 'Входим…' : 'Войти'}
        </button>
        {err && <p style={{ color: 'crimson' }}>{err}</p>}
        <p><a href="/auth/register">Нет аккаунта? Зарегистрируйтесь</a></p>
      </form>
    </main>
  );
}
