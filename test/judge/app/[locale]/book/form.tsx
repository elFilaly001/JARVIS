'use client'

import { useTranslations } from 'next-intl'
import { useActionState } from 'react'
import { button, field } from '@/components/ui'
import { book, type BookState } from './actions'

export function BookForm({ day, slots }: { day: string; slots: string[] }) {
  const t = useTranslations('book')
  const [state, send, sending] = useActionState<BookState, FormData>(book, { name: '', phone: '' })
  return (
    <form action={send} className="mt-10 grid gap-5">
      <input type="hidden" name="day" value={day} />
      <fieldset><legend>{t('time')}</legend>
        <div className="flex flex-wrap gap-3">{slots.map((slot) => (
          <label key={slot} htmlFor={slot} className="flex min-h-11 items-center gap-2 rounded-button border border-line px-4"><input id={slot} type="radio" name="slot" value={slot} required />{slot}</label>
        ))}</div>
      </fieldset>
      <div><label htmlFor="name">{t('name')}</label><input id="name" name="name" required defaultValue={state.name} className={field} /></div>
      <div><label htmlFor="phone">{t('phone')}</label><input id="phone" name="phone" type="tel" required defaultValue={state.phone} className={field} /></div>
      <button disabled={sending} className={button}>{t('send')}</button>
      {state.said && <p role="status" className={state.said === 'done' ? 'text-good' : 'text-bad'}>{t(state.said)}</p>}
    </form>
  )
}
