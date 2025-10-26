import Link from 'next/link';


const SUBJECTS = [
{ key: 'math', name: 'Математика' },
{ key: 'physics', name: 'Физика' },
{ key: 'programming', name: 'Программирование' }
];


export default function HomePage() {
return (
<main style={{ padding: 24 }}>
<h1>TestMaster</h1>
<p>Выберите предмет:</p>
<ul style={{ display: 'grid', gap: 12, listStyle: 'none', padding: 0 }}>
{SUBJECTS.map(s => (
<li key={s.key}>
<Link href={`/subject/${s.key}`}>➡️ {s.name}</Link>
</li>
))}
</ul>
</main>
);
}