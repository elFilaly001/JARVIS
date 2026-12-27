import { clock, minutes } from "./time.ts";

export type Booking = { start: string; length: number };

/** The times on which a repair of `length` minutes can start, one every half hour. */
export function freeSlots(open: string, close: string, length: number, bookings: Booking[]): string[] {
  const free: string[] = [];
  for (let start = minutes(open); start < minutes(close); start += 30) {
    const end = start + length;
    const taken = bookings.some((b) => start >= minutes(b.start) && start < minutes(b.start) + b.length);
    if (!taken) free.push(clock(start));
  }
  return free;
}
