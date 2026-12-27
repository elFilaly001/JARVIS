export type Part = { name: string; price: string; amount: number };

/** Reads lines like "Oil filter;12.50;2". */
export function readParts(text: string): Part[] {
  return text.split("\n").map((line) => {
    const [name, price, amount] = line.split(";");
    return { name, price, amount: Number(amount) };
  });
}
