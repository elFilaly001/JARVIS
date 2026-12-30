// MOCKED accounts, only for trying the pages: no real login, never put this online. The same functions as with a database, so the pages don't notice.
// Three people are there: user@example.com, staff@example.com (who works there) and admin@example.com, all with the password mocked-1234. Whoever registers is forgotten after a restart.
import { randomBytes } from 'node:crypto'
import { getLocale } from 'next-intl/server'
import { cookies } from 'next/headers'
import { notFound } from 'next/navigation'
import { redirect } from '@/i18n/navigation'
import { mock } from '@/lib/mock'

export type Account = { id: number; email: string; name: string; role: 'user' | 'staff' | 'admin' }
type Kept = Account & { password: string }

const people = mock<Kept>('accounts', [
  { email: 'user@example.com', name: 'Example user', role: 'user', password: 'mocked-1234' },
  { email: 'staff@example.com', name: 'Example staff', role: 'staff', password: 'mocked-1234' },
  { email: 'admin@example.com', name: 'Example admin', role: 'admin', password: 'mocked-1234' },
], [['email']])
const memory = globalThis as unknown as { mockedSessions?: Map<string, number> }
const sessions = (memory.mockedSessions ??= new Map())
if (process.env.MOCK_PEOPLE && sessions.size === 0) // only for the trial: people who are logged in already
  for (const [name, token] of Object.entries(JSON.parse(process.env.MOCK_PEOPLE) as Record<string, string>)) {
    const one = people.add({ email: `${name}@trial.example`, name: `Trial ${name}`, role: name === 'admin' || name === 'staff' ? name : 'user', password: '' })
    if (one) sessions.set(token, one.id)
  }

const COOKIE = 'session'
const tidy = (email: string) => email.trim().toLowerCase()

/** Makes a new account. False when that email address already has one. */
export async function createAccount(name: string, email: string, password: string): Promise<boolean> {
  return people.add({ email: tidy(email), name: name.trim(), role: 'user', password }) !== undefined
}

/** Logs somebody in. False when the email address and the password do not belong together. */
export async function signIn(email: string, password: string): Promise<boolean> {
  const found = people.all().find((p) => p.email === tidy(email) && p.password !== '' && p.password === password)
  if (!found) return false
  const token = randomBytes(32).toString('hex')
  sessions.set(token, found.id)
  const jar = await cookies()
  jar.set(COOKIE, token, { httpOnly: true, sameSite: 'lax', path: '/' })
  return true
}

export async function signOut(): Promise<void> {
  const jar = await cookies()
  sessions.delete(jar.get(COOKIE)?.value ?? '')
  jar.delete(COOKIE)
}

/** Who is logged in now, or undefined. */
export async function currentAccount(): Promise<Account | undefined> {
  const id = sessions.get((await cookies()).get(COOKIE)?.value ?? '')
  const found = people.all().find((p) => p.id === id)
  return found && { id: found.id, email: found.email, name: found.name, role: found.role }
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
  const one = people.all().find((p) => p.email === tidy(email) && p.role !== 'admin')
  return one !== undefined && people.change(one.id, { role: works ? 'staff' : 'user' })
}
