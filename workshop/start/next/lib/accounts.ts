// Passwords, sessions and who is logged in. Fixed and tested: call it, don't change it.
// A password is never kept as it was typed, only what scrypt makes of it, and nobody can turn that back.
import { createHash, randomBytes, scrypt, timingSafeEqual } from 'node:crypto'
import { getLocale } from 'next-intl/server'
import { cookies } from 'next/headers'
import { notFound } from 'next/navigation'
import { redirect } from '@/i18n/navigation'
import { get, run } from '@/lib/db'

run(`CREATE TABLE IF NOT EXISTS accounts (id INTEGER PRIMARY KEY AUTOINCREMENT, email TEXT NOT NULL UNIQUE, password TEXT NOT NULL,
  name TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'user', made_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)`)
run('CREATE TABLE IF NOT EXISTS sessions (token TEXT PRIMARY KEY, account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE, ends_at INTEGER NOT NULL)')
run('CREATE TABLE IF NOT EXISTS attempts (email TEXT NOT NULL, at INTEGER NOT NULL)')

/** What the rest of the site may know about somebody. Only scripts/make-admin.mjs makes somebody an admin, no page can. */
export type Account = { id: number; email: string; name: string; role: 'user' | 'staff' | 'admin' }

const COOKIE = 'session'
const STAYS = 14 * 24 * 60 * 60 * 1000 // two weeks
const WAIT = 15 * 60 * 1000 // after ten wrong passwords for one address

const mix = (password: string, salt: string) =>
  new Promise<Buffer>((resolve, reject) => scrypt(password, salt, 64, (error, key) => (error ? reject(error) : resolve(key))))
const hidden = (token: string) => createHash('sha256').update(token).digest('hex')
const tidy = (email: string) => email.trim().toLowerCase()

/** Makes a new account. False when that email address already has one. */
export async function createAccount(name: string, email: string, password: string): Promise<boolean> {
  const salt = randomBytes(16).toString('hex')
  const kept = `${salt}:${(await mix(password, salt)).toString('hex')}`
  return run('INSERT OR IGNORE INTO accounts (email, password, name) VALUES (?, ?, ?)', tidy(email), kept, name.trim()).changes === 1
}

/** Logs somebody in. False when the email address and the password do not belong together. */
export async function signIn(email: string, password: string): Promise<boolean> {
  const now = Date.now()
  run('DELETE FROM attempts WHERE at < ?', now - WAIT)
  if ((get<{ n: number }>('SELECT count(*) AS n FROM attempts WHERE email = ?', tidy(email))?.n ?? 0) >= 10) return false
  run('INSERT INTO attempts (email, at) VALUES (?, ?)', tidy(email), now) // counted before the slow part, so many at once don't slip through

  const found = get<{ id: number; password: string }>('SELECT id, password FROM accounts WHERE email = ?', tidy(email))
  const [salt, key] = (found?.password ?? `none:${'0'.repeat(128)}`).split(':') // the same work for an unknown address, so the time tells nothing
  const same = timingSafeEqual(await mix(password, salt), Buffer.from(key, 'hex'))
  if (!found || !same) return false

  const token = randomBytes(32).toString('hex')
  run('DELETE FROM attempts WHERE email = ?', tidy(email))
  run('DELETE FROM sessions WHERE ends_at < ?', now)
  run('INSERT INTO sessions (token, account_id, ends_at) VALUES (?, ?, ?)', hidden(token), found.id, now + STAYS)
  const jar = await cookies()
  jar.set(COOKIE, token, { httpOnly: true, sameSite: 'lax', secure: process.env.NODE_ENV === 'production' && process.env.TRIAL !== '1', path: '/', expires: new Date(now + STAYS) })
  return true
}

export async function signOut(): Promise<void> {
  const jar = await cookies()
  const token = jar.get(COOKIE)?.value
  if (token) run('DELETE FROM sessions WHERE token = ?', hidden(token))
  jar.delete(COOKIE)
}

/** Who is logged in now, or undefined. */
export async function currentAccount(): Promise<Account | undefined> {
  const token = (await cookies()).get(COOKIE)?.value
  if (!token) return undefined
  return get<Account>('SELECT a.id, a.email, a.name, a.role FROM sessions s JOIN accounts a ON a.id = s.account_id WHERE s.token = ? AND s.ends_at > ?', hidden(token), Date.now())
}

/** The first line of every page AND every action that is only for who is logged in. A stranger lands on the login page. */
export async function requireAccount(): Promise<Account> {
  const account = await currentAccount()
  if (account) return account
  return redirect({ href: '/login', locale: await getLocale() })
}

/** The same for who works there: staff, and the owner. For a visitor with an account the page isn't there. */
export async function requireStaff(): Promise<Account> {
  const account = await requireAccount()
  if (account.role === 'user') notFound()
  return account
}

/** The same for what only the owner of the site may see and do. For everybody else the page isn't there. */
export async function requireAdmin(): Promise<Account> {
  const account = await requireAccount()
  if (account.role !== 'admin') notFound()
  return account
}

/** The owner says who works here, or no longer does: somebody who has registered with that address. False when nobody has. */
export async function setStaff(email: string, works: boolean): Promise<boolean> {
  await requireAdmin()
  return run("UPDATE accounts SET role = ? WHERE email = ? AND role != 'admin'", works ? 'staff' : 'user', tidy(email)).changes === 1
}
