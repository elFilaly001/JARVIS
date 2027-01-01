import { setTimeout as wait } from "node:timers/promises";

const rows = new Map<string, number>();

/** A database far away: every question takes a moment. */
export const store = {
  async get(key: string): Promise<number> {
    await wait(1);
    return rows.get(key) ?? 0;
  },
  async set(key: string, value: number): Promise<void> {
    await wait(1);
    rows.set(key, value);
  },
};
