import { setTimeout as wait } from "node:timers/promises";

export const sent: string[] = [];

export async function confirm(buyer: string, show: string): Promise<void> {
  await wait(1);
  if (!buyer.includes("@")) throw new Error(`${buyer} is no address`);
  sent.push(`${buyer}: ${show}`);
}
