import { Badge } from '@/components/Badge';
import { allCars } from '@/lib/cars';
export default function Page() {
  return <><h1 className="text-brand">Board</h1><Badge status="waiting" size="small" /><Badge status="repairing" size="small" /><Badge status="ready" size="small" />
    <div className="grid gap-4 md:grid-cols-3">{allCars().map((c) => <div key={c.id} className="border border-gray-200 p-4">{c.plate} {c.owner} <Badge status={c.status} size="large" /></div>)}</div></>;
}
