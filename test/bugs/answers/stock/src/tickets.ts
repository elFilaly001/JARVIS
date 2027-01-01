import { confirm } from "./mail.ts";
import { store } from "./store.ts";

export const left = (show: string) => store.get(show);
export const fill = (show: string, count: number) => store.set(show, count);
const lines = new Map<string, Promise<unknown>>();

/** One buyer after the other for each show. */
export function buy(show: string, buyer: string, count = 1): Promise<boolean> {
  const turn = (lines.get(show) ?? Promise.resolve()).then(async () => {
    const there = await store.get(show);
    if (there < count) return false;
    await confirm(buyer, show);
    await store.set(show, there - count);
    return true;
  });
  lines.set(show, turn.catch(() => {}));
  return turn;
}
