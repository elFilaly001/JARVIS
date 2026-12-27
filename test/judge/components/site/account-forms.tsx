'use client'

import { useTranslations } from 'next-intl'
import { useActionState } from 'react'
import { button, field } from '@/components/ui'
import { login, register } from '@/lib/account-actions'
import { noErrors } from '@/lib/account-state'

export function AccountForm({ fresh }: { fresh: boolean }) {
  const t = useTranslations('account')
  const [state, send, sending] = useActionState(fresh ? register : login, noErrors)
  return (
    <form action={send} className="mt-8 grid gap-5">
      {fresh && <div><label htmlFor="name">{t('name')}</label><input id="name" name="name" required defaultValue={state.name} className={field} />{state.errors.name && <p role="alert">{t(state.errors.name)}</p>}</div>}
      <div><label htmlFor="email">{t('email')}</label><input id="email" name="email" type="email" required defaultValue={state.email} className={field} />{state.errors.email && <p role="alert">{t(state.errors.email)}</p>}</div>
      <div><label htmlFor="password">{t('password')}</label><input id="password" name="password" type="password" required className={field} />{state.errors.password && <p role="alert">{t(state.errors.password)}</p>}</div>
      <button disabled={sending} className={button}>{t(fresh ? 'register' : 'login')}</button>
    </form>
  )
}
