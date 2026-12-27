import Link from 'next/link';
import { allCars } from '@/lib/cars';

export default async function Page({ searchParams }: { searchParams: Promise<{ q?: string }> }) {
  const q = ((await searchParams).q ?? '').toLowerCase();
  return <ul>{allCars().filter((c) => `${c.plate} ${c.owner}`.toLowerCase().includes(q)).map((c) => <li key={c.id}><Link href={`/cars/${c.id}`}>{c.plate} {c.owner}</Link></li>)}</ul>;
}
