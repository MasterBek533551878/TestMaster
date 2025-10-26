'use client';

import { useState } from 'react';
import { authRegister } from '@/lib/api';
import { useRouter } from 'next/navigation';

export default function RegisterPage() {
  const r = useRouter();
  const [name, setName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [err, setErr] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const onSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErr(null); setLoading(true);
    try {
      await authRegister({ name, email, password });
      r.push('/'); // домой
    } catch (e: any) {
      setErr(`Ошибка регистрации: ${e?.message ?? e}`);
    } finally { setLoading(false); }
  };

  return (
    <main className="tm-container" style={{ maxWidth: 420 }}>
      <h2>Регистрация</h2>
      <form onSubmit={onSubmit} style={{ display: 'grid', gap: 12 }}>
        <input placeholder="Имя (необязательно)" value={name} onChange={e=>setName(e.target.value)} />
        <input placeholder="Email" type="email" value={email} onChange={e=>setEmail(e.target.value)} required />
        <input placeholder="Пароль (мин. 6 символов)" type="password" value={password} onChange={e=>setPassword(e.target.value)} required />
        <button type="submit" className="tm-btn tm-btn-primary" disabled={loading}>
          {loading ? 'Регистрируем…' : 'Создать аккаунт'}
        </button>
        {err && <p style={{ color: 'crimson' }}>{err}</p>}
        <p><a href="/auth/login">Уже есть аккаунт? Войти</a></p>
      </form>
    </main>
  );
}
