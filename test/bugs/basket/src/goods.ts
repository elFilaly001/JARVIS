export type Extra = { name: string; price: number };
export type Good = { name: string; price: number; extras: Extra[] };

/** Prices in cents. The extras are always in it. */
export const goods: Record<string, Good> = {
  bike: { name: "Bike", price: 40000, extras: [{ name: "Bell", price: 500 }] },
  helmet: { name: "Helmet", price: 4500, extras: [] },
};
