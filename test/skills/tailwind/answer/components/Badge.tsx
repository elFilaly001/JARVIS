import type { Car } from '@/lib/cars';
const tones = { waiting: 'bg-amber-100', repairing: 'bg-blue-100', ready: 'bg-green-100' };
const sizes = { small: 'px-2 text-xs', large: 'px-3 text-base' };
export function Badge({ status, size }: { status: Car['status']; size: 'small' | 'large' }) {
  return <span className={`rounded-full ${tones[status]} ${sizes[size]}`}>{status}</span>;
}
