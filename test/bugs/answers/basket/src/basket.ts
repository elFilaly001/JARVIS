import { goods, type Extra, type Good } from "./goods.ts";

export type Line = Good & { count: number };
export type Basket = { lines: Line[] };

export const empty: Basket = { lines: [] };

export function open(from: Basket = empty): Basket {
  return { lines: from.lines.map((line) => ({ ...line, extras: [...line.extras] })) };
}

export function add(basket: Basket, key: string, count = 1): Line {
  const line = { ...goods[key], extras: [...goods[key].extras], count };
  basket.lines.push(line);
  return line;
}

export function choose(line: Line, extra: Extra): void {
  line.extras.push(extra);
}
