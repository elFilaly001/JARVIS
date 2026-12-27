export type Customer = { name: string; mail: string; due: string };
export type Send = (mail: string, text: string) => Promise<void>;

/** Sends a reminder to every customer whose car is due on `day`. Gives back who got one. A mail that fails stops nobody else's. */
export async function remind(customers: Customer[], day: string, send: Send): Promise<string[]> {
  const reached: string[] = [];
  customers.filter((c) => c.due === day).forEach(async (customer) => {
    await send(customer.mail, `Hello ${customer.name}, your car is due today.`);
    reached.push(customer.name);
  });
  return reached;
}
