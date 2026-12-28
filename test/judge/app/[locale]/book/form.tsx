'use client'

import { useTranslations } from 'next-intl'
import { useActionState } from 'react'
import { Choice } from '@/components/site/choice'
import { button, field } from '@/components/ui'
import { book, type BookState } from './actions'

export function BookForm({ day, slots }: { day: string; slots: string[] }) {
  const t = useTranslations('book')
  const [state, send, sending] = useActionState<BookState, FormData>(book, { name: '', phone: '' })
  return (
    <form action={send} className="mt-10 grid gap-5">
      <input type="hidden" name="day" value={day} />
      <Choice name="slot" label={t('time')} options={slots.map((slot) => ({ value: slot, label: slot }))} />
      <div><label htmlFor="name">{t('name')}</label><input id="name" name="name" required defaultValue={state.name} className={field} /></div>
      <div><label htmlFor="phone">{t('phone')}</label><input id="phone" name="phone" type="tel" required defaultValue={state.phone} className={field} /></div>
      <button disabled={sending} className={button}>{t('send')}</button>
      {state.said && <p role="status" className={state.said === 'done' ? 'text-good' : 'text-bad'}>{t(state.said)}</p>}
    </form>
  )
}
