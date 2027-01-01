import { createHash, timingSafeEqual } from "node:crypto";

/** Every account has a salt of its own, so that two equal passwords don't look the same. */
export function saltFor(email: string): string {
  return createHash("sha256").update(`garage:${email}`).digest("hex").slice(0, 16);
}

export function hash(password: string, salt: string): string {
  return createHash("sha256").update(`${salt}:${password}`).digest("hex");
}

export function same(a: string, b: string): boolean {
  return a.length === b.length && timingSafeEqual(Buffer.from(a), Buffer.from(b));
}
