import type { Basket, Line } from "./basket.ts";

const ofLine = (line: Line) => line.count * line.extras.reduce((sum, extra) => sum + extra.price, line.price);

export function total(basket: Basket): number {
  return basket.lines.reduce((sum, line) => sum + ofLine(line), 0);
}
