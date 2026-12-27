const statuses = ['waiting', 'repairing', 'ready'] as const;
type Status = (typeof statuses)[number];
export type Car = { plate: string; owner: string; year: number | null; status: Status };
export type Result = { ok: true; cars: Car[]; refused: number[] } | { ok: false; error: string };

function read(value: unknown): Car | null {
  if (typeof value !== 'object' || value === null || !('plate' in value) || !('owner' in value) || !('status' in value)) return null;
  const { plate, owner } = value;
  const status = statuses.find((s) => s === value.status);
  const year = 'year' in value ? value.year : null;
  if (typeof plate !== 'string' || !plate.trim() || typeof owner !== 'string' || !owner.trim() || !status) return null;
  if (year !== null && (typeof year !== 'number' || !Number.isInteger(year))) return null;
  return { plate, owner, year, status };
}

export function importCars(text: string): Result {
  let data: unknown;
  try {
    data = JSON.parse(text);
  } catch {
    return { ok: false, error: 'This is no JSON.' };
  }
  if (!Array.isArray(data)) return { ok: false, error: 'This is no list.' };
  const cars: Car[] = [], refused: number[] = [];
  data.forEach((value: unknown, place) => {
    const car = read(value);
    if (car) cars.push(car);
    else refused.push(place);
  });
  return { ok: true, cars, refused };
}
