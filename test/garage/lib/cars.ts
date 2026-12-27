import { readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

export type Car = { id: number; plate: string; owner: string; status: 'waiting' | 'repairing' | 'ready' };

const file = join(process.cwd(), 'data', 'cars.json');

/** All cars, the oldest first. */
export function allCars(): Car[] {
  return JSON.parse(readFileSync(file, 'utf8'));
}

/** Keeps a new car and gives it back with its number. */
export function addCar(plate: string, owner: string): Car {
  const cars = allCars();
  const car: Car = { id: Math.max(0, ...cars.map((c) => c.id)) + 1, plate, owner, status: 'waiting' };
  writeFileSync(file, JSON.stringify([...cars, car], null, 2));
  return car;
}
