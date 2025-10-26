'use client';
import Link from 'next/link';


type Props = { subject: string; unlockedLevel: number };
export default function LevelGrid({ subject, unlockedLevel }: Props) {
const levels = [1,2,3,4,5];
return (
<div style={{ display: 'grid', gridTemplateColumns: 'repeat(5, 1fr)', gap: 12 }}>
{levels.map(l => (
<div key={l} style={{ border: '1px solid #ddd', padding: 16, textAlign: 'center' }}>
<div style={{ fontSize: 24 }}>L{l}</div>
{l <= unlockedLevel ? (
<Link href={`/level/${subject}/${l}`}>Начать</Link>
) : (
<span>🔒 Закрыт</span>
)}
</div>
))}
</div>
);
}