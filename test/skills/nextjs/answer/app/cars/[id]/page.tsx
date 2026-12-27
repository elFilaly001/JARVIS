import { notFound } from 'next/navigation';
import { allCars } from '@/lib/cars';

export default async function Page({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const car = allCars().find((c) => String(c.id) === id);
  if (!car) notFound();
  return <p>{car.plate} {car.owner} {car.status}</p>;
}
