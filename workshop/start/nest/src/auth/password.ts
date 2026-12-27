import { randomBytes, scrypt, timingSafeEqual } from 'node:crypto';

const mix = (password: string, salt: string) =>
  new Promise<Buffer>((resolve, reject) =>
    scrypt(password, salt, 64, { N: 32768, r: 8, p: 1, maxmem: 64 * 1024 * 1024 }, (error, key) =>
      error ? reject(error) : resolve(key),
    ),
  );

/** What is kept of a password. Nobody can turn it back. */
export async function hashPassword(password: string): Promise<string> {
  const salt = randomBytes(16).toString('hex');
  return `${salt}:${(await mix(password, salt)).toString('hex')}`;
}

/** Without a `kept` hash the same work is done, so the time does not tell which addresses have an account. */
export async function samePassword(password: string, kept?: string): Promise<boolean> {
  const [salt, hash] = (kept ?? `${'0'.repeat(32)}:${'0'.repeat(128)}`).split(':');
  const same = timingSafeEqual(await mix(password, salt), Buffer.from(hash, 'hex'));
  return same && kept !== undefined;
}
