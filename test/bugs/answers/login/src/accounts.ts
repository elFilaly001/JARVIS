import { hash, saltFor, same } from "./passwords.ts";
import { byEmail, save, type Account } from "./store.ts";

const clean = (email: string) => email.trim().toLowerCase();

export function register(email: string, password: string): Account {
  if (!/^\S+@\S+\.\S+$/.test(email.trim())) throw new Error("That is no email address");
  if (password.length < 8) throw new Error("The password is too short");
  if (byEmail(clean(email))) throw new Error("There is an account with this email already");
  const salt = saltFor(clean(email));
  return save({ email: clean(email), salt, hash: hash(password, salt) });
}

export function login(email: string, password: string): Account | null {
  const account = byEmail(clean(email));
  if (!account || !same(hash(password, saltFor(account.email)), account.hash)) return null;
  return account;
}
