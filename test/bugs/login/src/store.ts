export type Account = { id: number; email: string; salt: string; hash: string };

const accounts = new Map<string, Account>();

export function save(account: Omit<Account, "id">): Account {
  const row = { id: accounts.size + 1, ...account };
  accounts.set(row.email, row);
  return row;
}

export function byEmail(email: string): Account | undefined {
  return accounts.get(email);
}
