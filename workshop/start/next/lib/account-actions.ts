'use server'
// What the login and register forms call. Fixed: draw the forms as you like, with fields named name, email and password.
import { getLocale } from 'next-intl/server'
import { redirect } from '@/i18n/navigation'
import { createAccount, signIn, signOut } from '@/lib/accounts'
import type { AccountState } from '@/lib/account-state'

const text = (form: FormData, field: string) => String(form.get(field) ?? '').trim()

export async function register(_: AccountState, form: FormData): Promise<AccountState> {
  const name = text(form, 'name').slice(0, 100)
  const email = text(form, 'email').slice(0, 254)
  const password = String(form.get('password') ?? '').slice(0, 200)
  const errors: AccountState['errors'] = {}
  if (!name) errors.name = 'nameMissing'
  if (!/^\S+@\S+\.\S+$/.test(email)) errors.email = 'emailWrong'
  if (password.length < 8) errors.password = 'passwordShort'
  if (Object.keys(errors).length === 0 && !(await createAccount(name, email, password))) errors.email = 'emailTaken'
  if (Object.keys(errors).length > 0) return { errors, name, email }
  await signIn(email, password)
  return redirect({ href: '/', locale: await getLocale() })
}

export async function login(_: AccountState, form: FormData): Promise<AccountState> {
  const email = text(form, 'email').slice(0, 254)
  if (!(await signIn(email, String(form.get('password') ?? '').slice(0, 200)))) return { errors: { password: 'loginWrong' }, name: '', email }
  return redirect({ href: '/', locale: await getLocale() })
}

export async function logout(): Promise<void> {
  await signOut()
  redirect({ href: '/', locale: await getLocale() })
}
