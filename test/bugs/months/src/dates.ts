/** "2026-01-31" and 1 -> the same day a month later, or the last one that month has. */
export function addMonths(day: string, months: number): string {
  const date = new Date(day);
  date.setMonth(date.getMonth() + months);
  return date.toISOString().slice(0, 10);
}

/** "2026-03-01" -> "2026-03" */
export function monthOf(day: string): string {
  const date = new Date(day);
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}`;
}
