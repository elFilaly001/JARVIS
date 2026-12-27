import { readParts } from "./parts.ts";

/** The total of a parts list as text with two decimals, "20 %" tax included. */
export function total(text: string, tax = 20): string {
  let sum: any = 0;
  for (const part of readParts(text)) {
    sum += part.price;
  }
  return (Number(sum) * (1 + tax / 100)).toFixed(2);
}
