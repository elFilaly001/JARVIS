import { confirm } from "./mail.ts";
import { store } from "./store.ts";

export const left = (show: string) => store.get(show);
export const fill = (show: string, count: number) => store.set(show, count);

/** True when the buyer has his tickets. */
export async function buy(show: string, buyer: string, count = 1): Promise<boolean> {
  const there = await store.get(show);
  if (there < count) return false;
  await confirm(buyer, show);
  await store.set(show, there - count);
  return true;
}
