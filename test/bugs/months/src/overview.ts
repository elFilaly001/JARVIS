import { addMonths, monthOf } from "./dates.ts";

export type Payment = { day: string; cents: number };

/** The days on which a subscription is paid, the first one included. */
export function paymentDays(start: string, count: number): string[] {
  const days = [start];
  while (days.length < count) days.push(addMonths(days[days.length - 1], 1));
  return days;
}

/** What came in each month: { "2026-03": 4500 } */
export function perMonth(payments: Payment[]): Record<string, number> {
  const sums: Record<string, number> = {};
  for (const { day, cents } of payments) sums[monthOf(day)] = (sums[monthOf(day)] ?? 0) + cents;
  return sums;
}
